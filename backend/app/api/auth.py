import hashlib
import os
import secrets
from typing import Annotated
from uuid import UUID, uuid4

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from pydantic import BaseModel, Field


router = APIRouter(prefix="/auth", tags=["Accounts"])
passwords = PasswordHash.recommended()
dummy_hash = passwords.hash(secrets.token_urlsafe(32))
bearer = HTTPBearer(auto_error=False)


class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_]+$")
    password: str = Field(min_length=12, max_length=128)


def connect():
    return psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=3)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def get_token(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> str:
    if credentials is None:
        raise HTTPException(401, "Please sign in.", headers={"WWW-Authenticate": "Bearer"})
    return credentials.credentials


def current_user(token: Annotated[str, Depends(get_token)]) -> UUID:
    with connect() as db:
        row = db.execute(
            """
            SELECT user_id FROM login_sessions
            WHERE token_hash = %s AND expires_at > now()
            """,
            (token_hash(token),),
        ).fetchone()

    if row is None:
        raise HTTPException(401, "Please sign in again.")
    return row[0]


@router.post("/register", status_code=201)
def register(account: Credentials):
    user_id = uuid4()
    username = account.username.lower()
    password_hash = passwords.hash(account.password)

    with connect() as db:
        created = db.execute(
            """
            INSERT INTO app_users (id, username, password_hash)
            VALUES (%s, %s, %s)
            ON CONFLICT (username) DO NOTHING
            RETURNING id
            """,
            (user_id, username, password_hash),
        ).fetchone()

    if created is None:
        raise HTTPException(409, "That username is already in use.")
    return {"username": username}


@router.post("/login")
def login(account: Credentials):
    with connect() as db:
        row = db.execute(
            "SELECT id, password_hash FROM app_users WHERE username = %s",
            (account.username.lower(),),
        ).fetchone()

    stored_hash = row[1] if row else dummy_hash
    valid_password = passwords.verify(account.password, stored_hash)
    if row is None or not valid_password:
        raise HTTPException(401, "Incorrect username or password.")

    token = secrets.token_urlsafe(32)
    with connect() as db:
        db.execute(
            """
            INSERT INTO login_sessions (token_hash, user_id, expires_at)
            VALUES (%s, %s, now() + interval '1 hour')
            """,
            (token_hash(token), row[0]),
        )

    return {"access_token": token, "token_type": "bearer"}


@router.post("/logout", status_code=204)
def logout(token: Annotated[str, Depends(get_token)]):
    with connect() as db:
        db.execute("DELETE FROM login_sessions WHERE token_hash = %s", (token_hash(token),))
    return Response(status_code=204)