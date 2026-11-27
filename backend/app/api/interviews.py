from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from .auth import connect, current_user
from ..repositories.private_reports import get_private_report
from ..workflows.interview_prep import InterviewPack, interview_graph


router = APIRouter(prefix="/analyses", tags=["Interview preparation"])


@router.get("/{analysis_id}/interview-prep")
def read_interview_prep(
    analysis_id: UUID,
    user_id: Annotated[UUID, Depends(current_user)],
) -> InterviewPack:
    with connect() as connection:
        report = get_private_report(connection, user_id, analysis_id)

    if report is None:
        raise HTTPException(404, "Analysis not found.")

    result = interview_graph.invoke(
        {
            "target_role": report.target_role,
            "matched_skills": report.matched_skills,
            "missing_skills": report.missing_skills,
            "match_evidence": report.match_evidence,
        }
    )

    return InterviewPack(
        target_role=report.target_role,
        questions=result["questions"],
    )