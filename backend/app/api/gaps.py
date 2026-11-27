from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from .auth import connect, current_user
from ..repositories.private_reports import get_private_report
from ..workflows.gap_analysis import GapReport, gap_graph


router = APIRouter(prefix="/analyses", tags=["Skill gaps"])


@router.get("/{analysis_id}/gaps")
def read_skill_gaps(
    analysis_id: UUID,
    user_id: Annotated[UUID, Depends(current_user)],
) -> GapReport:
    with connect() as connection:
        report = get_private_report(connection, user_id, analysis_id)

    if report is None:
        raise HTTPException(status_code=404, detail="Analysis not found.")

    result = gap_graph.invoke(
        {
            "target_role": report.target_role,
            "missing_skills": report.missing_skills,
        }
    )

    return GapReport(target_role=report.target_role, tasks=result["tasks"])