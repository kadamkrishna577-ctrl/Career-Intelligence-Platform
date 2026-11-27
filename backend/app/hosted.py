"""Serve the portfolio build and apply the existing SQL migrations at startup."""

import os
from pathlib import Path

import psycopg
import uvicorn
from starlette.staticfiles import StaticFiles

from .main import app


ROOT = Path(__file__).resolve().parents[2]


def migrate(database_url: str) -> None:
    with psycopg.connect(database_url, autocommit=True, connect_timeout=15) as db:
        db.execute("SELECT pg_advisory_lock(342817026)")
        with psycopg.ClientCursor(db) as cursor:
            for path in sorted((ROOT / "backend" / "sql").glob("*.sql")):
                cursor.execute(path.read_text(encoding="utf-8"))


def main() -> None:
    migrate(os.environ["DATABASE_URL"])
    # The API routes are registered first. The React UI uses hash routes.
    app.mount("/", StaticFiles(directory=ROOT / "site", html=True), name="frontend")
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "10000")))


if __name__ == "__main__":
    main()
