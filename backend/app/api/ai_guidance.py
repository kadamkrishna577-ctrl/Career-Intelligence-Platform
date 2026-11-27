from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, Field, StringConstraints

from .auth import connect, current_user
from ..repositories.artifacts import list_artifacts, read_artifact, save_artifact
from ..repositories.private_reports import get_private_report
from ..services.gemini import GeminiError
from ..workflows.ai_guidance import AnswerFeedback, doubt_graph, guidance_graph, review_answer


router = APIRouter(prefix="/analyses", tags=["AI guidance"])


class PracticeAnswer(BaseModel):
    set_id: UUID
    question_number: int = Field(ge=1, le=10)
    answer: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=5000)]


class InterviewReview(BaseModel):
    set_id: UUID
    decision: Literal["approved", "rejected"]


class InterviewDoubt(BaseModel):
    doubt: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=1500)]
    set_id: UUID | None = None
    question_number: int | None = Field(default=None, ge=1, le=10)


def owned_report(db, user_id: UUID, analysis_id: UUID):
    report = get_private_report(db, user_id, analysis_id)
    if report is None:
        raise HTTPException(404, "Analysis not found.")
    return report


def current_interview(db, analysis_id: UUID, set_id: UUID, *, lock: bool = False) -> dict:
    saved = read_artifact(db, analysis_id, "interview", lock=lock)
    if not saved or saved.get("set_id") != str(set_id):
        raise HTTPException(409, "This question set has changed. Reload the latest set.")
    return saved


@router.get("/{analysis_id}/tool-results")
def get_tool_results(analysis_id: UUID, user_id: Annotated[UUID, Depends(current_user)]) -> dict:
    with connect() as db:
        owned_report(db, user_id, analysis_id)
        return list_artifacts(db, analysis_id)


@router.put("/{analysis_id}/interview-review")
def review_interview(
    analysis_id: UUID, body: InterviewReview, user_id: Annotated[UUID, Depends(current_user)],
) -> dict:
    with connect() as db:
        owned_report(db, user_id, analysis_id)
        saved = current_interview(db, analysis_id, body.set_id, lock=True)
        saved["decision"] = body.decision
        save_artifact(db, analysis_id, "interview", saved)
    return saved


@router.post("/{analysis_id}/interview-feedback")
def interview_feedback(
    analysis_id: UUID,
    body: PracticeAnswer,
    user_id: Annotated[UUID, Depends(current_user)],
) -> AnswerFeedback:
    with connect() as db:
        report = owned_report(db, user_id, analysis_id)
        saved = current_interview(db, analysis_id, body.set_id)
        if saved["decision"] != "approved":
            raise HTTPException(409, "Approve the interview questions before submitting answers.")
        question = saved["guide"]["questions"][body.question_number - 1]["question"]
    try:
        result = review_answer(report.target_role, question, body.answer)
    except GeminiError as error:
        raise HTTPException(503, str(error)) from error
    with connect() as db:
        saved = current_interview(db, analysis_id, body.set_id, lock=True)
        if saved["decision"] != "approved":
            raise HTTPException(409, "The questions are no longer approved.")
        save_artifact(db, analysis_id, f"feedback:{body.set_id}:{body.question_number}", {
            "set_id": str(body.set_id), "question_number": body.question_number,
            "question": question, "answer": body.answer, "feedback": result.model_dump(),
        })
    return result


@router.post("/{analysis_id}/interview-doubts")
def answer_doubt(
    analysis_id: UUID, body: InterviewDoubt, user_id: Annotated[UUID, Depends(current_user)],
) -> dict:
    question = None
    with connect() as db:
        report = owned_report(db, user_id, analysis_id)
        if body.question_number is not None:
            if body.set_id is None:
                raise HTTPException(422, "Choose a current question set.")
            saved = current_interview(db, analysis_id, body.set_id)
            question = saved["guide"]["questions"][body.question_number - 1]["question"]
    try:
        result = doubt_graph.invoke({"context": {
            "target_role": report.target_role,
            "interview_question": question,
            "doubt": body.doubt,
        }})["answer"]
    except GeminiError as error:
        raise HTTPException(503, str(error)) from error
    record = {"doubt": body.doubt, "question": question, "answer": result.model_dump()}
    with connect() as db:
        save_artifact(db, analysis_id, f"doubt:{uuid4()}", record)
    return record


@router.post("/{analysis_id}/ai/{tool}")
def generate_guidance(
    analysis_id: UUID,
    tool: Literal["gaps", "interview", "market"],
    user_id: Annotated[UUID, Depends(current_user)],
    location: Annotated[str, Query(min_length=2, max_length=80)] = "India",
) -> dict:
    location = location.strip()
    if len(location) < 2:
        raise HTTPException(422, "Enter a location with at least two characters.")
    with connect() as db:
        report = owned_report(db, user_id, analysis_id)
    if tool == "gaps" and not report.missing_skills:
        empty = {"guide": {"overview": "All reviewed skills were found.", "gaps": []}}
        with connect() as db:
            save_artifact(db, analysis_id, tool, empty)
        return empty
    result = guidance_graph.invoke({
        "tool": tool,
        "location": location,
        "context": {
            "target_role": report.target_role,
            "job_description": report.job_description,
            "matched_skills": report.matched_skills[:20],
            "missing_skills": report.missing_skills[:20],
            "resume_evidence": {
                skill: report.match_evidence[skill][:150]
                for skill in report.matched_skills[:20] if skill in report.match_evidence
            },
        },
    })
    if tool != "market" and result.get("error"):
        raise HTTPException(503, result["error"])
    if tool == "market" and not result.get("market_retrieved_at"):
        raise HTTPException(503, result.get("search_note") or "Market search failed.")
    payload = jsonable_encoder({key: result[key] for key in (
        "guide", "sources", "search_note", "market_retrieved_at", "error"
    ) if key in result})
    if tool == "interview":
        payload.update(set_id=str(uuid4()), decision="pending")
    with connect() as db:
        save_artifact(db, analysis_id, tool, payload)
    return payload
