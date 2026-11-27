CREATE TABLE IF NOT EXISTS resume_rewrites (
    id UUID PRIMARY KEY,
    analysis_id UUID NOT NULL REFERENCES skill_analyses(id) ON DELETE CASCADE,
    original TEXT NOT NULL,
    suggested TEXT NOT NULL,
    approved_text TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    approved_at TIMESTAMPTZ
);