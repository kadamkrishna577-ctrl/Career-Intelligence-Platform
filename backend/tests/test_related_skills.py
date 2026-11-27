import json

from backend.app.workflows import related_skills


def test_related_tools_need_job_wording_and_resume_mentions(monkeypatch):
    def generate(instruction, context, *, schema):
        assert context == {"job_description": "Experience building applications with LLMs."}
        return json.dumps({"groups": [
            {"wording": "applications with LLMs", "keywords": ["LangGraph", "LangChain"]},
            {"wording": "Deploy to Kubernetes", "keywords": ["Kubernetes"]},
        ]})

    monkeypatch.setattr(related_skills, "generate_text", generate)
    assert related_skills.match_related_skills(
        "Experience building applications with LLMs.",
        "Built an interview assistant with LangGraph.",
    ) == [{
        "wording": "applications with LLMs",
        "keywords": ["LangGraph", "LangChain"],
        "evidence": {"LangGraph": "LangGraph"},
    }]
