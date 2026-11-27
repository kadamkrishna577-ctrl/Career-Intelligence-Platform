import json
from io import BytesIO
from urllib.error import HTTPError

from backend.app.schemas.analyses import SkillMatchResponse
from backend.app.services import gemini
from backend.app.workflows import career_strategist, market_intel


def test_gemini_uses_backup_on_model_error(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "synthetic-test-key")
    monkeypatch.setenv("GEMINI_MODEL", "models/old-model")
    urls = []

    def fake_open(request, timeout):
        urls.append(request.full_url)
        if len(urls) == 1:
            raise HTTPError(request.full_url, 404, "Not found", {}, BytesIO())
        return BytesIO(b'{"candidates":[{"content":{"parts":[{"text":"A sample rewrite"}]}}]}')

    monkeypatch.setattr(gemini, "urlopen", fake_open)
    assert gemini.generate_text("Rewrite this bullet", {"original": "sample"}) == "A sample rewrite"
    assert urls[0].endswith("/old-model:generateContent")
    assert urls[1].endswith(f"/{gemini.DEFAULT_MODEL}:generateContent")


def make_plan(**options):
    return career_strategist.strategy_graph.invoke({
        "report": SkillMatchResponse(
            target_role="Backend Developer", matched_skills=["Python"],
            missing_skills=["Docker"], coverage_percent=50, recommendations=[],
        ),
        "approved_bullets": ["Built a Python API."],
        **options,
    })["plan"]


def test_optional_providers_feed_the_plan(monkeypatch):
    monkeypatch.setattr(market_intel, "search_market", lambda query: [
        {"title": "Example job", "url": "https://example.com/jobs", "content": "Docker"}
    ])
    monkeypatch.setattr(career_strategist, "generate_text", lambda instruction, context, **options: json.dumps({
        "start_here": "Start with Docker.",
        "weeks": [
            {"week": i, "steps": ["Try the task.", "Test the result."], "example": "A short demo."}
            for i in range(1, 5)
        ],
    }))
    plan = make_plan(include_ai=True, include_market=True)
    assert len(plan.weeks) == 4
    assert "Built a Python API." in plan.weeks[0].actions[0]
    assert plan.market_sources[0].title == "Example job"
    assert plan.ai_briefing == "Start with Docker."
    assert plan.weeks[1].example == "A short demo."


def test_plan_survives_missing_providers(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    plan = make_plan(include_ai=True, include_market=True)
    assert len(plan.weeks) == 4
    assert plan.ai_briefing is None
    assert "GEMINI_API_KEY" in plan.ai_note
    assert "TAVILY_API_KEY" in plan.market_note
