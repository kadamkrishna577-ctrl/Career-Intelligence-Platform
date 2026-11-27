import json
import os
import re
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel
from typing_extensions import NotRequired, TypedDict


class MarketSource(BaseModel):
    title: str
    url: str
    excerpt: str


class MarketReport(BaseModel):
    target_role: str
    location: str
    query: str
    retrieved_at: datetime
    sources: list[MarketSource]


class MarketState(TypedDict):
    target_role: str
    location: str
    report: NotRequired[MarketReport]


class MarketSearchError(Exception):
    pass


def search_market(query: str) -> list[dict]:
    key = os.getenv("TAVILY_API_KEY", "").strip()
    if not key:
        raise MarketSearchError("Set TAVILY_API_KEY in the backend terminal.")
    if not re.fullmatch(r"[!-~]+", key):
        raise MarketSearchError("The Tavily key contains whitespace or hidden characters. Copy it again.")

    request = Request(
        "https://api.tavily.com/search",
        method="POST",
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        },
        data=json.dumps({
            "query": query,
            "search_depth": "basic",
            "max_results": 5,
            "include_answer": False,
        }).encode("utf-8"),
    )

    try:
        with urlopen(request, timeout=20) as response:
            data = json.load(response)
    except HTTPError as error:
        status = error.code
        error.close()
        advice = {
            401: "Check the Tavily API key.",
            403: "Check the Tavily key and project access.",
            429: "Check your Tavily rate limit or quota.",
            432: "Check your Tavily credits.",
        }
        raise MarketSearchError(
            f"Tavily HTTP {status}. {advice.get(status, 'Try again later.')}"
        ) from None
    except (URLError, TimeoutError, ValueError) as error:
        raise MarketSearchError("Market search is temporarily unavailable.") from error

    if not isinstance(data, dict) or not isinstance(data.get("results"), list):
        raise MarketSearchError("Search provider returned an unexpected response.")

    return data["results"]


def collect_market_sources(state: MarketState) -> dict:
    role = state["target_role"]
    location = state["location"]
    query = f"{role} jobs in {location} hiring skills requirements"
    sources = []
    seen = set()

    for item in search_market(query):
        if not isinstance(item, dict):
            continue

        url = str(item.get("url") or "").strip()
        title = str(item.get("title") or "").strip()

        try:
            parsed = urlsplit(url)
            valid_url = parsed.scheme in {"http", "https"} and bool(parsed.hostname)
        except ValueError:
            valid_url = False

        if not title or not valid_url or url in seen:
            continue

        seen.add(url)
        sources.append(MarketSource(
            title=title,
            url=url,
            excerpt=str(item.get("content") or "").strip()[:600],
        ))

    return {
        "report": MarketReport(
            target_role=role,
            location=location,
            query=query,
            retrieved_at=datetime.now(timezone.utc),
            sources=sources,
        )
    }


market_graph = (
    StateGraph(MarketState)
    .add_node("market_intel", collect_market_sources)
    .add_edge(START, "market_intel")
    .add_edge("market_intel", END)
    .compile()
)
