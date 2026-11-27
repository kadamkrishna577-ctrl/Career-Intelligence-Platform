from uuid import UUID

from psycopg.types.json import Jsonb


def save_artifact(db, analysis_id: UUID, kind: str, payload: dict) -> None:
    db.execute(
        """
        INSERT INTO analysis_artifacts (analysis_id, kind, payload)
        VALUES (%s, %s, %s)
        ON CONFLICT (analysis_id, kind) DO UPDATE
        SET payload = EXCLUDED.payload, updated_at = CURRENT_TIMESTAMP
        """,
        (analysis_id, kind, Jsonb(payload)),
    )


def read_artifact(db, analysis_id: UUID, kind: str, *, lock: bool = False) -> dict | None:
    sql = "SELECT payload FROM analysis_artifacts WHERE analysis_id = %s AND kind = %s"
    if lock:
        sql += " FOR UPDATE"
    row = db.execute(sql, (analysis_id, kind)).fetchone()
    return row[0] if row else None


def list_artifacts(db, analysis_id: UUID) -> dict:
    rows = db.execute(
        """
        SELECT kind, payload FROM analysis_artifacts
        WHERE analysis_id = %s ORDER BY updated_at, kind
        """,
        (analysis_id,),
    ).fetchall()
    return dict(rows)
