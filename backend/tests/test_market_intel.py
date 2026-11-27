import pytest

from backend.app.workflows import market_intel


def run_graph():
    return market_intel.market_graph.invoke({
        "target_role": "Backend Developer",
        "location": "India",
    })["report"]


def test_query_uses_role_and_location_and_preserves_source(monkeypatch):
    def fake_search(query):
        assert "Backend Developer" in query
        assert "India" in query
        return [{
            "title": "Example backend role",
            "url": "https://example.com/jobs/backend",
            "content": "The listing mentions Python and PostgreSQL.",
        }]

    monkeypatch.setattr(market_intel, "search_market", fake_search)
    report = run_graph()

    assert report.sources[0].title == "Example backend role"
    assert report.sources[0].url == "https://example.com/jobs/backend"
    assert report.retrieved_at.tzinfo is not None


def test_duplicate_and_invalid_links_are_filtered(monkeypatch):
    item = {"title": "Job listing", "url": "https://example.com/job"}
    monkeypatch.setattr(
        market_intel,
        "search_market",
        lambda query: [item, item, {"title": "Broken", "url": "invalid"}],
    )
    assert len(run_graph().sources) == 1


def test_empty_search_returns_empty_sources(monkeypatch):
    monkeypatch.setattr(market_intel, "search_market", lambda query: [])
    assert run_graph().sources == []


def test_missing_key_gives_clear_error(monkeypatch):
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    with pytest.raises(market_intel.MarketSearchError, match="TAVILY_API_KEY"):
        run_graph()