from uuid import UUID, uuid4

import psycopg
from psycopg.types.json import Jsonb

from ..schemas.analyses import SkillMatchResponse


def save_private_report(
    connection: psycopg.Connection,
    owner_id: UUID,
    report: SkillMatchResponse,
) -> UUID:
    report_id = uuid4()

    connection.execute(
        """
        INSERT INTO skill_analyses (id, owner_id, result)
        VALUES (%s, %s, %s)
        """,
        (report_id, owner_id, Jsonb(report.model_dump())),
    )

    return report_id


def get_private_report(
    connection: psycopg.Connection,
    owner_id: UUID,
    report_id: UUID,
) -> SkillMatchResponse | None:
    row = connection.execute(
        """
        SELECT result
        FROM skill_analyses
        WHERE owner_id = %s AND id = %s
        """,
        (owner_id, report_id),
    ).fetchone()

    if row is None:
        return None

    return SkillMatchResponse.model_validate(row[0])


def list_private_reports(
    connection: psycopg.Connection,
    owner_id: UUID,
) -> list[dict]:
    rows = connection.execute(
        """
        SELECT id, result->>'target_role', created_at
        FROM skill_analyses
        WHERE owner_id = %s
        ORDER BY created_at DESC, id DESC
        LIMIT 20
        """,
        (owner_id,),
    ).fetchall()

    return [
        {"analysis_id": report_id, "target_role": role, "created_at": created_at}
        for report_id, role, created_at in rows
    ]