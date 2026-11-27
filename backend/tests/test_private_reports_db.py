import os
from uuid import uuid4

import psycopg
import pytest

from backend.app.repositories.private_reports import (
    get_private_report,
    list_private_reports,
    save_private_report,
)
from backend.app.schemas.analyses import SkillMatchResponse


def test_reports_belong_to_their_owner():
    database_url = os.getenv("TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("Set TEST_DATABASE_URL to run the PostgreSQL ownership test.")

    connection = psycopg.connect(database_url)
    try:
        first_user = uuid4()
        second_user = uuid4()

        for user_id in (first_user, second_user):
            connection.execute(
                """
                INSERT INTO app_users (id, username, password_hash)
                VALUES (%s, %s, %s)
                """,
                (user_id, f"test-{user_id}", "unused-test-value"),
            )

        report = SkillMatchResponse(
            target_role="Backend Developer",
            matched_skills=["Python"],
            missing_skills=["Docker"],
            coverage_percent=50,
            recommendations=["Practice packaging a Python app with Docker."],
        )

        report_id = save_private_report(connection, first_user, report)

        assert get_private_report(connection, first_user, report_id) == report
        assert get_private_report(connection, second_user, report_id) is None

        first_history = list_private_reports(connection, first_user)
        assert [entry["analysis_id"] for entry in first_history] == [report_id]
        assert list_private_reports(connection, second_user) == []
    finally:
        connection.rollback()
        connection.close()