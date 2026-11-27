from backend.app.workflows import resume_rewriter


def test_rewriter_preserves_original_and_adds_suggestion(monkeypatch):
    original = "made a backend in python that saves reports in postgres"
    expected = "Built a Python backend that saves reports in PostgreSQL."

    def fake_generate(bullet, role):
        assert bullet == original
        assert role == "Backend Developer"
        return expected

    monkeypatch.setattr(resume_rewriter, "generate_bullet", fake_generate)

    result = resume_rewriter.rewrite_graph.invoke({
        "original": original,
        "target_role": "Backend Developer",
    })

    assert result["original"] == original
    assert result["suggested"] == expected