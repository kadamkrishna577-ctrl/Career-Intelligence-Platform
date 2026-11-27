import os
from contextlib import nullcontext
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient

from backend.app.api import rewrites
from backend.app.api.auth import current_user
from backend.app.main import app
from backend.app.repositories.private_reports import save_private_report
from backend.app.schemas.analyses import SkillMatchResponse
from backend.app.workflows import resume_rewriter


def test_user_can_review_save_and_reopen_a_rewrite(monkeypatch):
    database_url = os.getenv("TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("Set TEST_DATABASE_URL to run this database test.")

    owner_id = uuid4()
    other_user_id = uuid4()

    original = "made a python backend that saves reports in postgres"
    suggestion = "Built a Python backend that saves reports in PostgreSQL."
    final_wording = "Built a Python API to store skill-match reports in PostgreSQL."

    db = psycopg.connect(database_url)

    try:
        # Both sample accounts and the report live in this test transaction.
        for user_id in (owner_id, other_user_id):
            db.execute(
                """
                INSERT INTO app_users (id, username, password_hash)
                VALUES (%s, %s, %s)
                """,
                (user_id, f"review-test-{user_id}", "unused-test-value"),
            )

        report = SkillMatchResponse(
            target_role="Backend Developer",
            matched_skills=["Python", "PostgreSQL"],
            missing_skills=[],
            coverage_percent=100,
            recommendations=[],
        )
        report_id = save_private_report(db, owner_id, report)

        # The API uses our test connection so we can undo all writes afterward.
        monkeypatch.setattr(rewrites, "connect", lambda: nullcontext(db))

        # Run the actual graph with a predictable answer from the model step.
        def sample_generation(bullet, role):
            assert bullet == original
            assert role == "Backend Developer"
            return suggestion

        monkeypatch.setattr(resume_rewriter, "generate_bullet", sample_generation)
        app.dependency_overrides[current_user] = lambda: owner_id

        with TestClient(app) as client:
            path = f"/analyses/{report_id}/rewrites"

            # 1. Generate a draft. The user has not approved anything yet.
            created = client.post(path, json={"original": original})
            assert created.status_code == 201, created.text
            draft = created.json()
            assert draft["original"] == original
            assert draft["suggested"] == suggestion
            assert draft["approved_text"] is None

            # 2. Save the user's edited wording.
            approval_path = f"{path}/{draft['rewrite_id']}/approval"
            approved = client.put(
                approval_path,
                json={"approved_text": final_wording},
            )
            assert approved.status_code == 200, approved.text

            # 3. Fetch it again and check all three versions.
            reopened = client.get(path)
            assert reopened.status_code == 200, reopened.text
            assert reopened.json() == [
                {
                    "rewrite_id": draft["rewrite_id"],
                    "original": original,
                    "suggested": suggestion,
                    "approved_text": final_wording,
                    "reason": None,
                    "rejected": False,
                    "status": "approved",
                }
            ]

            # 4. A different account cannot read or change this user's rewrite.
            app.dependency_overrides[current_user] = lambda: other_user_id
            assert client.get(path).status_code == 404
            denied = client.put(
                approval_path,
                json={"approved_text": "An edit from the wrong account."},
            )
            assert denied.status_code == 404

    finally:
        app.dependency_overrides.pop(current_user, None)
        db.rollback()
        db.close()
