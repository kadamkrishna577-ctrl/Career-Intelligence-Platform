from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel
from typing_extensions import NotRequired, TypedDict


class InterviewQuestion(BaseModel):
    skill: str
    category: str
    question: str
    follow_up: str
    answer_guide: str


class InterviewPack(BaseModel):
    target_role: str
    questions: list[InterviewQuestion]


class InterviewState(TypedDict):
    target_role: str
    matched_skills: list[str]
    missing_skills: list[str]
    match_evidence: dict[str, str]
    questions: NotRequired[list[InterviewQuestion]]


# Each entry has a practice question, a follow-up, and an answer guide.
PRACTICE_QUESTIONS = {
    "Docker": (
        "How would you package a Python API so another developer can run it?",
        "The container starts, but the API is unreachable. What would you check?",
        "Explain the Dockerfile, startup command, listening address, and port mapping.",
    ),
    "PostgreSQL": (
        "How would you store a user's report and retrieve it later?",
        "How would you make sure a user can retrieve only their own reports?",
        "Describe the primary key, owner ID, and a query that checks both.",
    ),
    "SQL": (
        "How would you list every user and the number of reports they created?",
        "How would your query include users who have created zero reports?",
        "Explain the tables, LEFT JOIN, GROUP BY, and which column you count.",
    ),
    "FastAPI": (
        "How would you build an endpoint that accepts a résumé PDF?",
        "What response would you return for an oversized upload?",
        "Cover the request fields, file-size check, response model, and error handling.",
    ),
    "React": (
        "How would you display a saved report when someone opens its link?",
        "What should the page show while loading or when the report cannot be found?",
        "Cover the report ID, API request, loading state, and error state.",
    ),
}


def build_questions(state: InterviewState) -> dict:
    questions = []
    role = state["target_role"]

    for skill in state["matched_skills"][:3]:
        evidence = state["match_evidence"].get(skill)
        opening = (
            f'Your résumé mentions “{evidence}”.'
            if evidence else f"Your report lists {skill} as a match."
        )
        questions.append(
            InterviewQuestion(
                skill=skill,
                category="Résumé discussion",
                question=f"{opening} What have you done with {skill} that relates to a {role} role?",
                follow_up="Which part did you personally handle, and how did you check the result?",
                answer_guide="Describe a real example, your contribution, and how you tested it. "
                             "If your experience is from coursework, say so.",
            )
        )

    for skill in state["missing_skills"][:3]:
        question, follow_up, guide = PRACTICE_QUESTIONS.get(
            skill,
            (
                f"Where could {skill} help in a project for a {role}?",
                "What small experiment would you run to check your approach?",
                "Explain the problem, how you would use the skill, and what success would look like.",
            ),
        )
        questions.append(
            InterviewQuestion(
                skill=skill,
                category="Gap practice",
                question=question,
                follow_up=follow_up,
                answer_guide=guide,
            )
        )

    return {"questions": questions}


interview_graph = (
    StateGraph(InterviewState)
    .add_node("interview_prep", build_questions)
    .add_edge(START, "interview_prep")
    .add_edge("interview_prep", END)
    .compile()
)