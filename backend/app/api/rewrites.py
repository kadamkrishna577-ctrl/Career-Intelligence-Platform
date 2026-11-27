from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pydantic import BaseModel, StringConstraints, computed_field

from .auth import connect, current_user
from .analyses import read_resume
from ..repositories.private_reports import get_private_report
from ..services.gemini import GeminiError
from ..workflows.resume_review import review_graph
from ..workflows.resume_rewriter import RewriteError, rewrite_graph


router = APIRouter(prefix="/analyses", tags=["Résumé rewriter"])
User = Annotated[UUID, Depends(current_user)]
Bullet = Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=2000)]


class DraftRequest(BaseModel):
    original: Bullet


class ApprovalRequest(BaseModel):
    approved_text: Bullet


class RewriteResponse(BaseModel):
    rewrite_id: UUID
    original: str
    suggested: str
    approved_text: str | None
    reason: str | None = None
    rejected: bool = False

    @computed_field
    @property
    def status(self) -> str:
        if self.rejected:
            return "rejected"
        return "approved" if self.approved_text else "pending"


def from_row(row) -> RewriteResponse:
    return RewriteResponse(
        rewrite_id=row[0], original=row[1], suggested=row[2], approved_text=row[3],
        reason=row[4], rejected=row[5],
    )


def read_drafts(db, analysis_id: UUID) -> list[RewriteResponse]:
    rows = db.execute(
        """
        SELECT id, original, suggested, approved_text, review_reason, rejected_at IS NOT NULL
        FROM resume_rewrites WHERE analysis_id = %s ORDER BY created_at DESC, id DESC
        """,
        (analysis_id,),
    ).fetchall()
    return [from_row(row) for row in rows]


@router.post("/{analysis_id}/rewrites/scan")
def scan_resume(analysis_id: UUID, file: UploadFile, user_id: User) -> dict:
    with connect() as db:
        report = get_private_report(db, user_id, analysis_id)
    if report is None:
        raise HTTPException(404, "Analysis not found.")
    _, resume_text = read_resume(file)
    try:
        result = review_graph.invoke({
            "pdf_text": resume_text,
            "target_role": report.target_role,
            "job_description": report.job_description,
        })
    except GeminiError as error:
        raise HTTPException(503, str(error)) from error
    drafts = []
    with connect() as db:
        for item in result["suggestions"]:
            existing = db.execute(
                """
                SELECT id, original, suggested, approved_text, review_reason, rejected_at IS NOT NULL
                FROM resume_rewrites
                WHERE analysis_id = %s AND original = %s AND suggested = %s
                ORDER BY created_at DESC LIMIT 1
                """,
                (analysis_id, item["original"], item["suggested"]),
            ).fetchone()
            if existing:
                drafts.append(from_row(existing))
                continue
            draft = RewriteResponse(rewrite_id=uuid4(), approved_text=None, **item)
            db.execute(
                """
                INSERT INTO resume_rewrites (id, analysis_id, original, suggested, review_reason)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (draft.rewrite_id, analysis_id, draft.original, draft.suggested, draft.reason),
            )
            drafts.append(draft)
    return {"lines_reviewed": len(result["lines"]), "drafts": drafts}


@router.post("/{analysis_id}/rewrites", status_code=201)
def create_draft(
    analysis_id: UUID, body: DraftRequest, user_id: User
) -> RewriteResponse:
    with connect() as db:
        report = get_private_report(db, user_id, analysis_id)

    if report is None:
        raise HTTPException(404, "Analysis not found.")

    try:
        result = rewrite_graph.invoke({
            "original": body.original,
            "target_role": report.target_role,
        })
    except RewriteError as error:
        raise HTTPException(503, str(error)) from error

    draft = RewriteResponse(
        rewrite_id=uuid4(),
        original=body.original,
        suggested=result["suggested"],
        approved_text=None,
    )

    with connect() as db:
        db.execute(
            """
            INSERT INTO resume_rewrites (id, analysis_id, original, suggested)
            VALUES (%s, %s, %s, %s)
            """,
            (draft.rewrite_id, analysis_id, draft.original, draft.suggested),
        )

    return draft


@router.get("/{analysis_id}/rewrites")
def list_drafts(analysis_id: UUID, user_id: User) -> list[RewriteResponse]:
    with connect() as db:
        if get_private_report(db, user_id, analysis_id) is None:
            raise HTTPException(404, "Analysis not found.")

        return read_drafts(db, analysis_id)


@router.put("/{analysis_id}/rewrites/{rewrite_id}/approval")
def approve_draft(
    analysis_id: UUID, rewrite_id: UUID, body: ApprovalRequest, user_id: User
) -> RewriteResponse:
    with connect() as db:
        row = db.execute(
            """
            UPDATE resume_rewrites AS r
            SET approved_text = %s, approved_at = CURRENT_TIMESTAMP, rejected_at = NULL
            FROM skill_analyses AS a
            WHERE r.id = %s AND r.analysis_id = %s
              AND a.id = r.analysis_id AND a.owner_id = %s
            RETURNING r.id, r.original, r.suggested, r.approved_text, r.review_reason, false
            """,
            (body.approved_text, rewrite_id, analysis_id, user_id),
        ).fetchone()
        if row is not None:
            db.execute("DELETE FROM analysis_artifacts WHERE analysis_id = %s AND kind = 'roadmap'", (analysis_id,))

    if row is None:
        raise HTTPException(404, "Rewrite not found.")

    return from_row(row)


@router.put("/{analysis_id}/rewrites/{rewrite_id}/rejection")
def reject_draft(analysis_id: UUID, rewrite_id: UUID, user_id: User) -> RewriteResponse:
    with connect() as db:
        row = db.execute(
            """
            UPDATE resume_rewrites AS r
            SET approved_text = NULL, approved_at = NULL, rejected_at = CURRENT_TIMESTAMP
            FROM skill_analyses AS a
            WHERE r.id = %s AND r.analysis_id = %s
              AND a.id = r.analysis_id AND a.owner_id = %s
            RETURNING r.id, r.original, r.suggested, r.approved_text, r.review_reason, true
            """,
            (rewrite_id, analysis_id, user_id),
        ).fetchone()
        if row is not None:
            db.execute("DELETE FROM analysis_artifacts WHERE analysis_id = %s AND kind = 'roadmap'", (analysis_id,))
    if row is None:
        raise HTTPException(404, "Rewrite not found.")
    return from_row(row)
