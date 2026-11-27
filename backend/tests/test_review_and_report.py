import json
from uuid import uuid4

from backend.app.api.final_report import compile_report
from backend.app.api.rewrites import RewriteResponse
from backend.app.schemas.analyses import SkillMatchResponse
from backend.app.workflows import ai_guidance, resume_review


def test_scan_uses_real_source_lines_and_filters_new_numbers(monkeypatch):
    monkeypatch.setattr(resume_review, "generate_text", lambda *args, **kwargs: json.dumps({
        "suggestions": [
            {"line_number": 1, "reason": "Name what you tested.", "rewrite": "Helped test the billing API."},
            {"line_number": 2, "reason": "Add specific wording.", "rewrite": "Reduced the queue delay by 37%."},
        ],
    }))
    result = resume_review.review_graph.invoke({
        "pdf_text": "Contact: name@example.com\n- Helped write tests for the billing API.\n- Worked on improving the job queue.",
        "target_role": "Backend Developer", "job_description": None,
    })
    assert len(result["lines"]) == 2
    assert result["suggestions"] == [{
        "original": "Helped write tests for the billing API.",
        "suggested": "Helped test the billing API.",
        "reason": "Name what you tested.",
    }]


def test_doubt_agent_and_report_include_explanations_and_approval(monkeypatch):
    monkeypatch.setattr(ai_guidance, "generate_text", lambda *args, **kwargs: json.dumps({
        "short_answer": "A retry repeats a request.", "explanation": ["Detect a temporary failure.", "Try again."],
        "worked_example": "Reopen a failed connection.", "common_mistake": "Trying forever.",
        "self_check": "When should you stop?",
    }))
    answer = ai_guidance.doubt_graph.invoke({"context": {"doubt": "What is a retry?"}})["answer"]
    draft = RewriteResponse(
        rewrite_id=uuid4(), original="Helped write tests", suggested="Wrote API tests",
        approved_text="Helped write API tests", reason="Name the tested feature.",
    )
    report = SkillMatchResponse(
        target_role="Backend Developer", matched_skills=["Python"], missing_skills=["Docker"],
        coverage_percent=50, semantic_score=80, ats_score=62, recommendations=[],
        match_evidence={"Python": "Python scripts"},
    )
    content = compile_report(report, [draft], {"doubt:1": {
        "doubt": "What is a retry?", "question": None, "answer": answer.model_dump(),
    }})
    for section in ("ATS estimate", "Skill gaps", "Résumé rewrites", "Interview preparation",
                    "Interview doubts", "Market intelligence", "Four-week career roadmap"):
        assert section in content
    assert "Approved wording: Helped write API tests" in content
    assert "Python scripts" in content
    assert "A retry repeats a request." in content
    assert "Keywords add 30.0 points. Text similarity adds 32.0 points." in content
