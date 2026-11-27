import pytest

from backend.app.workflows.skill_match import skill_match_graph


@pytest.mark.parametrize(
    "resume, skills, expected_matched, expected_missing, expected_score",
    [
        (
            "Built APIs with Python and FastAPI.",
            ["Python", "FastAPI", "Docker", "Redis"],
            ["Python", "FastAPI"],
            ["Docker", "Redis"],
            50.0,
        ),
        (
            "Used PYTHON and sql for reporting.",
            ["Python", "SQL"],
            ["Python", "SQL"],
            [],
            100.0,
        ),
        (
            "Managed PostgreSQL databases.",
            ["SQL"],
            [],
            ["SQL"],
            0.0,
        ),
    ],
)
def test_skill_matching(
    resume, skills, expected_matched, expected_missing, expected_score
):
    result = skill_match_graph.invoke(
        {"resume_text": resume, "required_skills": skills}
    )

    assert result["matched_skills"] == expected_matched
    assert result["missing_skills"] == expected_missing
    assert result["coverage_percent"] == expected_score
    assert len(result["recommendations"]) == len(expected_missing)