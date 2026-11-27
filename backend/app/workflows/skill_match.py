import json
import re
from pathlib import Path

from langgraph.graph import END, START, StateGraph
from typing_extensions import NotRequired, TypedDict


PROJECT_ROOT = Path(__file__).resolve().parents[3]
CATALOG_PATH = PROJECT_ROOT / "shared" / "skill_catalog.json"

with CATALOG_PATH.open(encoding="utf-8") as catalog_file:
    SKILL_CATALOG: dict[str, list[str]] = json.load(catalog_file)

# Both "postgres" and "postgresql" point to "PostgreSQL".
DISPLAY_NAMES = {
    spelling.casefold(): display_name
    for display_name, aliases in SKILL_CATALOG.items()
    for spelling in [display_name, *aliases]
}


class SkillMatchState(TypedDict):
    resume_text: str
    required_skills: list[str]
    matched_skills: NotRequired[list[str]]
    missing_skills: NotRequired[list[str]]
    coverage_percent: NotRequired[float]
    recommendations: NotRequired[list[str]]
    match_evidence: NotRequired[dict[str, str]]


def score_skills(state: SkillMatchState) -> dict:
    resume = state["resume_text"]
    matched: list[str] = []
    missing: list[str] = []
    evidence: dict[str, str] = {}
    seen: set[str] = set()

    for raw_skill in state["required_skills"]:
        clean_skill = " ".join(raw_skill.split())
        if not clean_skill:
            continue

        display_name = DISPLAY_NAMES.get(clean_skill.casefold(), clean_skill)
        key = display_name.casefold()

        if key in seen:
            continue
        seen.add(key)

        # Custom skills entered by the user also work.
        aliases = SKILL_CATALOG.get(display_name, [clean_skill])
        alternatives = [
            r"\s+".join(re.escape(word) for word in alias.split())
            for alias in sorted(aliases, key=len, reverse=True)
        ]
        pattern = rf"(?<!\w)(?:{'|'.join(alternatives)})(?!\w)"
        match = re.search(pattern, resume, flags=re.IGNORECASE)

        if match:
            matched.append(display_name)
            evidence[display_name] = match.group(0)
        else:
            missing.append(display_name)

    total = len(matched) + len(missing)
    return {
        "matched_skills": matched,
        "missing_skills": missing,
        "coverage_percent": round(100 * len(matched) / total, 1) if total else 0.0,
        "match_evidence": evidence,
    }


def recommend_practice(state: SkillMatchState) -> dict:
    return {
        "recommendations": [
            f"Build a small project using {skill} and document what you learned."
            for skill in state["missing_skills"]
        ]
    }


skill_match_graph = (
    StateGraph(SkillMatchState)
    .add_node("score_skills", score_skills)
    .add_node("recommend_practice", recommend_practice)
    .add_edge(START, "score_skills")
    .add_edge("score_skills", "recommend_practice")
    .add_edge("recommend_practice", END)
    .compile()
)