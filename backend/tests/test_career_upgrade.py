import json
from contextlib import nullcontext
from io import BytesIO
from uuid import uuid4

from fastapi.testclient import TestClient

from backend.app.api import ai_guidance, analyses
from backend.app.api.auth import current_user
from backend.app.main import app
from backend.app.schemas.analyses import SkillMatchResponse
from backend.app.services import ats
from backend.app.workflows import ai_guidance as workflow, market_intel


def test_embedding_comparison_uses_two_documents(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "synthetic")

    def embed(request, timeout):
        assert request.full_url.endswith(":batchEmbedContents")
        inputs = json.loads(request.data)["requests"]
        assert [item["content"]["parts"][0]["text"] for item in inputs] == ["resume", "job"]
        return BytesIO(b'{"embeddings":[{"values":[1,0]},{"values":[3,4]}]}')

    monkeypatch.setattr(ats, "urlopen", embed)
    assert ats.semantic_similarity("resume", "job") == 60.0


def test_ats_response_exposes_and_saves_both_signals(monkeypatch):
    saved = []
    monkeypatch.setattr(analyses, "connect", nullcontext)
    monkeypatch.setattr(analyses, "extract_resume_text", lambda contents: "Built a Python API.")
    monkeypatch.setattr(analyses, "semantic_similarity", lambda resume, job: 80.0)

    def save(db, user, report):
        saved.append(report)
        return uuid4()

    monkeypatch.setattr(analyses, "save_private_report", save)
    app.dependency_overrides[current_user] = uuid4
    try:
        response = TestClient(app).post("/analyses/skill-match", data={
            "target_role": "Backend Developer",
            "required_skills": "Python, Docker",
            "job_description": "Build and deploy Python applications using Docker.",
            "include_semantic": "true",
        }, files={"file": ("sample.pdf", b"synthetic", "application/pdf")})
    finally:
        app.dependency_overrides.pop(current_user, None)
    assert response.status_code == 200, response.text
    assert response.json()["ats_score"] == saved[0].ats_score == 62.0
    assert response.json()["coverage_percent"] == 50.0
    assert response.json()["semantic_score"] == 80.0


def test_interview_uses_job_context_and_checks_report_ownership(monkeypatch):
    owner = uuid4()
    report = SkillMatchResponse(
        target_role="Backend Developer", matched_skills=["Python"], missing_skills=["Docker"],
        coverage_percent=50, recommendations=[], job_description="Build reliable API endpoints.",
    )
    monkeypatch.setattr(ai_guidance, "connect", nullcontext)
    monkeypatch.setattr(ai_guidance, "get_private_report", lambda db, user, rid: report if user == owner else None)
    artifacts = {}
    monkeypatch.setattr(ai_guidance, "save_artifact", lambda db, aid, kind, value: artifacts.update({kind: value}))
    monkeypatch.setattr(ai_guidance, "read_artifact", lambda db, aid, kind, **kw: artifacts.get(kind))
    monkeypatch.setattr(ai_guidance, "review_answer", lambda role, question, answer: workflow.AnswerFeedback(
        strengths=["You reproduced the issue."], improvements=["Add a failing test."],
        next_question="How would you handle retries?",
    ))

    def question_set(instruction, context, *, schema):
        assert context["job_description"] == report.job_description
        assert "exactly ten distinct questions" in instruction
        assert "questions" in schema["properties"]
        return json.dumps({"overview": "Try these aloud.", "questions": [
            {
                "topic": f"Topic {number}", "question": f"How would you handle scenario {number} in an API?",
                "difficulty": difficulty,
                "follow_up": "How would you check your fix?",
                "interviewer_focus": "Explain your reasoning.",
                "answer_outline": ["Reproduce the problem.", "Verify the fix."],
                "common_mistake": "Skipping verification.",
            }
            for number, difficulty in enumerate(["Easy"] * 3 + ["Medium"] * 4 + ["Hard"] * 3, 1)
        ]})

    monkeypatch.setattr(workflow, "generate_text", question_set)
    base = f"/analyses/{uuid4()}"
    try:
        client = TestClient(app)
        app.dependency_overrides[current_user] = uuid4
        assert client.post(base + "/ai/interview").status_code == 404
        app.dependency_overrides[current_user] = lambda: owner
        response = client.post(base + "/ai/interview")
        assert response.status_code == 200, response.text
        payload = response.json()
        assert payload["decision"] == "pending"
        assert [item["difficulty"] for item in payload["guide"]["questions"]] == ["Easy"] * 3 + ["Medium"] * 4 + ["Hard"] * 3
        answer = {"set_id": payload["set_id"], "question_number": 1, "answer": "I would reproduce the issue."}
        assert client.post(base + "/interview-feedback", json=answer).status_code == 409
        review = {"set_id": payload["set_id"], "decision": "approved"}
        assert client.put(base + "/interview-review", json=review).json()["decision"] == "approved"
        assert client.post(base + "/interview-feedback", json=answer).status_code == 200
        assert artifacts[f"feedback:{payload['set_id']}:1"]["answer"] == answer["answer"]
        review["decision"] = "rejected"
        assert client.put(base + "/interview-review", json=review).json()["decision"] == "rejected"
        assert client.post(base + "/interview-feedback", json=answer).status_code == 409
    finally:
        app.dependency_overrides.pop(current_user, None)


def test_market_keeps_sources_when_gemini_is_unavailable(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(market_intel, "search_market", lambda query: [
        {"title": "Sample", "url": "https://example.com/job", "content": "Python API work"}
    ])
    result = workflow.guidance_graph.invoke({
        "tool": "market", "context": {"target_role": "Backend Developer"}, "location": "India",
    })
    assert result["sources"][0].url == "https://example.com/job"
    assert "GEMINI_API_KEY" in result["error"]
    assert "guide" not in result
