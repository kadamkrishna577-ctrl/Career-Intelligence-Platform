from contextlib import nullcontext
from io import BytesIO
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from pypdf import PdfWriter

from backend.app.api import analyses
from backend.app.api.auth import current_user
from backend.app.main import app


client = TestClient(app)


def test_private_report_requires_login():
    response = client.get(f"/analyses/skill-match/{uuid4()}")
    assert response.status_code == 401


def test_create_and_reopen_uses_signed_in_owner(monkeypatch):
    owner = uuid4()
    stored = {}

    def save_report(db, user_id, report):
        report_id = uuid4()
        stored[(user_id, report_id)] = report
        return report_id

    monkeypatch.setattr(analyses, "connect", nullcontext)
    monkeypatch.setattr(analyses, "extract_resume_text", lambda data: "Python and SQL")
    monkeypatch.setattr(analyses, "save_private_report", save_report)
    monkeypatch.setattr(
        analyses, "get_private_report",
        lambda db, user_id, report_id: stored.get((user_id, report_id)),
    )
    app.dependency_overrides[current_user] = lambda: owner

    try:
        created = client.post(
            "/analyses/skill-match",
            data={"target_role": "Backend Developer", "required_skills": "Python, SQL, Docker"},
            files={"file": ("sample.pdf", b"sample", "application/pdf")},
        )
        assert created.status_code == 200, created.text
        body = created.json()
        report_id = UUID(body["analysis_id"])
        assert (owner, report_id) in stored
        assert body["coverage_percent"] == 66.7

        path = f"/analyses/skill-match/{report_id}"
        assert client.get(path).json() == body

        other_user = uuid4()
        app.dependency_overrides[current_user] = lambda: other_user
        assert client.get(path).status_code == 404
    finally:
        app.dependency_overrides.pop(current_user, None)


def test_text_file_is_rejected():
    response = client.post(
        "/analyses/resume-preview",
        files={"file": ("notes.txt", b"Plain text", "text/plain")},
    )
    assert response.status_code == 415


def test_blank_pdf_returns_helpful_error():
    writer = PdfWriter()
    writer.add_blank_page(width=300, height=300)
    pdf = BytesIO()
    writer.write(pdf)

    response = client.post(
        "/analyses/resume-preview",
        files={"file": ("blank.pdf", pdf.getvalue(), "application/pdf")},
    )
    assert response.status_code == 422
    assert "No selectable text" in response.json()["detail"]