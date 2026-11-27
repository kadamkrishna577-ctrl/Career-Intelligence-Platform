from backend.app.workflows.interview_prep import interview_graph


def make_pack(matched, missing, evidence):
    result = interview_graph.invoke(
        {
            "target_role": "Backend Developer",
            "matched_skills": matched,
            "missing_skills": missing,
            "match_evidence": evidence,
        }
    )
    return result["questions"]


def test_question_uses_actual_resume_spelling():
    questions = make_pack(["PostgreSQL"], [], {"PostgreSQL": "Postgres"})
    assert len(questions) == 1
    assert "“Postgres”" in questions[0].question
    assert questions[0].category == "Résumé discussion"


def test_docker_gap_gets_a_practice_question():
    questions = make_pack([], ["Docker"], {})
    assert questions[0].category == "Gap practice"
    assert "container" in questions[0].follow_up
    assert "port mapping" in questions[0].answer_guide


def test_older_report_without_evidence_still_works():
    questions = make_pack(["Python"], [], {})
    assert "Python" in questions[0].question


def test_custom_skill_gets_a_question():
    questions = make_pack([], ["Apache Airflow"], {})
    assert "Apache Airflow" in questions[0].question
    assert "Backend Developer" in questions[0].question