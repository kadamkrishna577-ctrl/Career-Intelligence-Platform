BEGIN;

CREATE TABLE IF NOT EXISTS analysis_artifacts (
    analysis_id UUID NOT NULL REFERENCES skill_analyses(id) ON DELETE CASCADE,
    kind TEXT NOT NULL,
    payload JSONB NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (analysis_id, kind)
);

ALTER TABLE resume_rewrites ADD COLUMN IF NOT EXISTS review_reason TEXT;
ALTER TABLE resume_rewrites ADD COLUMN IF NOT EXISTS rejected_at TIMESTAMPTZ;

COMMIT;
