from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query

from .auth import connect, current_user
from ..repositories.private_reports import get_private_report
from ..workflows.market_intel import MarketReport, MarketSearchError, market_graph


router = APIRouter(prefix="/analyses", tags=["Market intelligence"])


@router.post("/{analysis_id}/market-search")
def run_market_search(
    analysis_id: UUID,
    user_id: Annotated[UUID, Depends(current_user)],
    location: Annotated[str, Query(min_length=2, max_length=80)] = "India",
) -> MarketReport:
    location = location.strip()
    if len(location) < 2:
        raise HTTPException(422, "Enter a location, such as India or Pune.")

    with connect() as db:
        report = get_private_report(db, user_id, analysis_id)

    if report is None:
        raise HTTPException(404, "Analysis not found.")

    try:
        result = market_graph.invoke({
            "target_role": report.target_role,
            "location": location,
        })
    except MarketSearchError as error:
        raise HTTPException(503, str(error)) from error

    return result["report"]