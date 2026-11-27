from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query

from .auth import connect, current_user
from ..repositories.artifacts import read_artifact, save_artifact
from ..repositories.private_reports import get_private_report
from ..workflows.career_strategist import CareerPlan, strategy_graph


router = APIRouter(prefix="/analyses", tags=["Career strategy"])


@router.post("/{analysis_id}/career-plan")
def create_career_plan(
    analysis_id: UUID,
    user_id: Annotated[UUID, Depends(current_user)],
    include_market: bool = False,
    location: Annotated[str, Query(min_length=2, max_length=80)] = "India",
    include_ai: bool = False,
) -> CareerPlan:
    location = location.strip()
    if include_market and len(location) < 2:
        raise HTTPException(422, "Enter a location for the market search.")

    with connect() as db:
        report = get_private_report(db, user_id, analysis_id)
        if report is None:
            raise HTTPException(404, "Analysis not found.")

        rows = db.execute(
            """
            SELECT approved_text
            FROM resume_rewrites
            WHERE analysis_id = %s AND approved_text IS NOT NULL
            ORDER BY approved_at DESC, id DESC
            LIMIT 2
            """,
            (analysis_id,),
        ).fetchall()
        gaps = (read_artifact(db, analysis_id, "gaps") or {}).get("guide", {}).get("gaps", [])
        interview = read_artifact(db, analysis_id, "interview") or {}
        approved_questions = interview["guide"]["questions"] if interview.get("decision") == "approved" else []

    result = strategy_graph.invoke({
        "report": report,
        "approved_bullets": [row[0] for row in rows],
        "priority_gap": gaps[0] if gaps else None,
        "approved_questions": [approved_questions[0], approved_questions[-1]] if approved_questions else [],
        "include_market": include_market,
        "location": location,
        "include_ai": include_ai,
    })
    plan = result["plan"]
    with connect() as db:
        save_artifact(db, analysis_id, "roadmap", plan.model_dump(mode="json"))
    return plan
