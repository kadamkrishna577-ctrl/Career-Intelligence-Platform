import os
from uuid import UUID, uuid4

import psycopg
from psycopg.types.json import Jsonb

from ..schemas.analyses import SkillMatchResponse


def save_analysis(result: SkillMatchResponse) -> UUID:
    analysis_id = uuid4()

    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        connection.execute(
            "INSERT INTO skill_analyses (id, result) VALUES (%s, %s)",
            (analysis_id, Jsonb(result.model_dump())),
        )

    return analysis_id


def get_analysis(analysis_id: UUID) -> SkillMatchResponse | None:
    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        row = connection.execute(
            "SELECT result FROM skill_analyses WHERE id = %s",
            (analysis_id,),
        ).fetchone()

    if row is None:
        return None

    return SkillMatchResponse.model_validate(row[0])