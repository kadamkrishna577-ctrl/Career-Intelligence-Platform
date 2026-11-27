from backend.app.schemas.analyses import SkillMatchResponse
from backend.app.workflows.career_strategist import strategy_graph


def make_plan(missing, approved):
    report = SkillMatchResponse(
        target_role="Backend Developer",
        matched_skills=["PostgreSQL"],
        missing_skills=missing,
        coverage_percent=50 if missing else 100,
        recommendations=[],
        match_evidence={"PostgreSQL": "Postgres"},
    )
    return strategy_graph.invoke({
        "report": report,
        "approved_bullets": approved,
        "market_sources": [],
        "market_note": "Market search was turned off.",
    })["plan"]


def test_plan_has_four_weeks_in_order():
    plan = make_plan(["Docker"], [])
    assert [week.week for week in plan.weeks] == [1, 2, 3, 4]
    assert all(week.actions and week.milestone for week in plan.weeks)


def test_plan_uses_real_gap_and_resume_evidence():
    plan = make_plan(["Docker"], [])
    assert "Dockerfile" in " ".join(plan.weeks[1].actions)
    interview = " ".join(plan.weeks[2].actions)
    assert "Postgres" in interview
    assert "container" in interview


def test_approved_wording_is_preserved():
    bullet = "Built a Python API that saves reports in PostgreSQL."
    plan = make_plan([], [bullet])
    assert bullet in " ".join(plan.weeks[0].actions)


def test_full_coverage_still_gives_a_practical_goal():
    plan = make_plan([], [])
    assert "demo" in " ".join(plan.weeks[1].actions)
    assert plan.market_sources == []