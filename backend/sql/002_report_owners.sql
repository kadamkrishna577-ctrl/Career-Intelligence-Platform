BEGIN;

CREATE TABLE IF NOT EXISTS app_users (
    id UUID PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

ALTER TABLE skill_analyses
    ADD COLUMN IF NOT EXISTS owner_id UUID REFERENCES app_users(id);

CREATE INDEX IF NOT EXISTS skill_analyses_owner_history_idx
    ON skill_analyses (owner_id, created_at DESC, id DESC);

COMMIT;