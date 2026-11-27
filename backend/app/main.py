import os

import psycopg
from fastapi import FastAPI, HTTPException

from .api.analyses import router as analyses_router
from .api.ai_guidance import router as guidance_router
from .api.auth import router as auth_router
from .api.gaps import router as gaps_router
from .api.interviews import router as interviews_router
from .api.market import router as market_router
from .api.rewrites import router as rewrites_router
from .api.final_report import router as final_report_router
from .api.strategy import router as strategy_router


app = FastAPI(title="Career Intelligence Platform API", version="0.8.0")

app.include_router(auth_router)
app.include_router(analyses_router)
app.include_router(gaps_router)
app.include_router(rewrites_router)
app.include_router(interviews_router)
app.include_router(market_router)
app.include_router(strategy_router)
app.include_router(guidance_router)
app.include_router(final_report_router)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "healthy"}


@app.get("/ready")
def readiness_check() -> dict[str, str]:
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise HTTPException(503, "DATABASE_URL is missing.")

    try:
        with psycopg.connect(database_url, connect_timeout=3) as db:
            db.execute("SELECT owner_id FROM skill_analyses LIMIT 0")
            db.execute("SELECT username, password_hash FROM app_users LIMIT 0")
            db.execute("SELECT token_hash, user_id, expires_at FROM login_sessions LIMIT 0")
            db.execute("SELECT approved_text, review_reason, rejected_at FROM resume_rewrites LIMIT 0")
            db.execute("SELECT kind, payload FROM analysis_artifacts LIMIT 0")
    except psycopg.Error as error:
        raise HTTPException(503, "Check PostgreSQL and the project SQL scripts.") from error

    return {"status": "ready"}
