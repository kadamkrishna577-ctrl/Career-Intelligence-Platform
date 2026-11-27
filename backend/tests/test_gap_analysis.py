from backend.app.workflows.gap_analysis import gap_graph


def run_gap_analysis(skills):
    return gap_graph.invoke(
        {"target_role": "Backend Developer", "missing_skills": skills}
    )["tasks"]


def test_docker_has_a_practical_task():
    tasks = run_gap_analysis(["Docker"])
    assert len(tasks) == 1
    assert tasks[0].skill == "Docker"
    assert "Dockerfile" in tasks[0].practice_task
    assert "container" in tasks[0].completion_check


def test_aliases_generate_one_task():
    tasks = run_gap_analysis(["Postgres", "PostgreSQL"])
    assert [task.skill for task in tasks] == ["PostgreSQL"]


def test_no_missing_skills_returns_no_tasks():
    assert run_gap_analysis([]) == []


def test_custom_skill_gets_a_fallback_task():
    tasks = run_gap_analysis(["Apache Airflow"])
    assert tasks[0].skill == "Apache Airflow"
    assert "Backend Developer" in tasks[0].practice_task