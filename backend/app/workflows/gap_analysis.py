from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel
from typing_extensions import NotRequired, TypedDict

from .skill_match import DISPLAY_NAMES


class GapTask(BaseModel):
    skill: str
    practice_task: str
    completion_check: str


class GapReport(BaseModel):
    target_role: str
    tasks: list[GapTask]


class GapState(TypedDict):
    target_role: str
    missing_skills: list[str]
    tasks: NotRequired[list[GapTask]]


PRACTICE_GUIDES = {
    "Docker": (
        "Write a Dockerfile for one of your existing apps and build the image.",
        "Start a container and successfully use one feature of the app.",
    ),
    "PostgreSQL": (
        "Save one project result in PostgreSQL and retrieve it by ID.",
        "Restart the app and confirm that you can still retrieve the same result.",
    ),
    "SQL": (
        "Write a JOIN query that answers a question using two related tables.",
        "Check the returned rows against a small example you calculated yourself.",
    ),
    "FastAPI": (
        "Build an endpoint that accepts input and returns a structured response.",
        "Show one successful request and one invalid request with the expected errors.",
    ),
    "Python": (
        "Write a Python function that solves a small task in your project.",
        "Test it with a normal input, an empty input, and an invalid input.",
    ),
    "React": (
        "Build a form that sends data to your backend and displays its response.",
        "Demonstrate the loading, success, and error states.",
    ),
    "LangGraph": (
        "Connect two nodes so the second node uses the first node's output.",
        "Run a sample input and explain what each node added to the state.",
    ),
}


def build_gap_tasks(state: GapState) -> dict:
    tasks = []
    seen = set()

    for raw_skill in state["missing_skills"]:
        cleaned = " ".join(raw_skill.split())
        if not cleaned:
            continue

        skill = DISPLAY_NAMES.get(cleaned.casefold(), cleaned)
        if skill.casefold() in seen:
            continue
        seen.add(skill.casefold())

        task, check = PRACTICE_GUIDES.get(
            skill,
            (
                f"Build a small example using {skill} for a task relevant "
                f"to a {state['target_role']} role.",
                f"Run the example and explain how you used {skill}.",
            ),
        )

        tasks.append(
            GapTask(skill=skill, practice_task=task, completion_check=check)
        )

    return {"tasks": tasks}


gap_graph = (
    StateGraph(GapState)
    .add_node("gap_analyzer", build_gap_tasks)
    .add_edge(START, "gap_analyzer")
    .add_edge("gap_analyzer", END)
    .compile()
)