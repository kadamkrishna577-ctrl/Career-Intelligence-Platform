from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile

from .auth import connect, current_user
from ..repositories.private_reports import (
    get_private_report,
    list_private_reports,
    save_private_report,
)
from ..schemas.analyses import (
    AnalysisPreviewResponse,
    AnalysisRequest,
    ResumePreviewResponse,
    SavedSkillMatchResponse,
    SkillMatchResponse,
)
from ..services.resume import MAX_RESUME_BYTES, ResumeError, extract_resume_text
from ..services.ats import semantic_similarity
from ..services.gemini import GeminiError
from ..workflows.related_skills import match_related_skills
from ..workflows.skill_match import skill_match_graph


router = APIRouter(prefix="/analyses", tags=["Analyses"])
SignedInUser = Annotated[UUID, Depends(current_user)]


def read_resume(file: UploadFile) -> tuple[bytes, str]:
    contents = file.file.read(MAX_RESUME_BYTES + 1)
    try:
        return contents, extract_resume_text(contents)
    except ResumeError as error:
        raise HTTPException(error.status_code, str(error)) from error


@router.post("/preview")
def preview_analysis(request: AnalysisRequest) -> AnalysisPreviewResponse:
    return AnalysisPreviewResponse(
        target_role=request.target_role,
        job_description_word_count=len(request.job_description.split()),
    )


@router.post("/resume-preview")
def preview_resume(file: UploadFile) -> ResumePreviewResponse:
    contents, text = read_resume(file)
    return ResumePreviewResponse(
        filename=file.filename or "resume.pdf",
        size_bytes=len(contents),
        text=text,
    )


@router.post("/skill-match")
def match_skills(
    user_id: SignedInUser,
    file: UploadFile,
    target_role: Annotated[str, Form(min_length=2)],
    required_skills: Annotated[str, Form()] = "",
    job_description: Annotated[str, Form(max_length=7000)] = "",
    include_semantic: Annotated[bool, Form()] = False,
    include_related: Annotated[bool, Form()] = False,
) -> SavedSkillMatchResponse:
    role = target_role.strip()
    skills = [s.strip() for s in required_skills.split(",") if s.strip()]
    if len(role) < 2 or (not skills and not include_related):
        raise HTTPException(422, "Enter a target role and at least one skill.")
    job_description = job_description.strip()
    if (include_semantic or include_related) and len(job_description) < 20:
        raise HTTPException(422, "Enter a job description of at least 20 characters for AI analysis.")

    _, resume_text = read_resume(file)
    result = skill_match_graph.invoke(
        {"resume_text": resume_text, "required_skills": skills}
    )

    related_skills = []
    related_skills_note = None
    if include_related:
        try:
            related_skills = match_related_skills(job_description, resume_text)
            if not related_skills:
                related_skills_note = "No related keywords were suggested for this description."
        except GeminiError:
            related_skills_note = "Related keyword suggestions are temporarily unavailable. Try again later."

    semantic_score = None
    semantic_note = None
    if include_semantic:
        try:
            semantic_score = semantic_similarity(resume_text, job_description)
        except GeminiError as error:
            semantic_note = str(error).replace("Gemini", "the AI provider")
    keyword_score = result["coverage_percent"]
    ats_score = round(0.6 * keyword_score + 0.4 * semantic_score, 1) if semantic_score is not None and skills else None

    report = SkillMatchResponse(
        target_role=role,
        matched_skills=result["matched_skills"],
        missing_skills=result["missing_skills"],
        coverage_percent=result["coverage_percent"],
        recommendations=result["recommendations"],
        match_evidence=result["match_evidence"],
        job_description=job_description or None,
        semantic_score=semantic_score,
        ats_score=ats_score,
        semantic_note=semantic_note,
        related_skills=related_skills,
        related_skills_note=related_skills_note,
    )
    with connect() as db:
        report_id = save_private_report(db, user_id, report)

    return SavedSkillMatchResponse(analysis_id=report_id, **report.model_dump())


@router.get("/history")
def history(user_id: SignedInUser):
    with connect() as db:
        return list_private_reports(db, user_id)


@router.get("/skill-match/{analysis_id}")
def read_skill_match(analysis_id: UUID, user_id: SignedInUser) -> SavedSkillMatchResponse:
    with connect() as db:
        report = get_private_report(db, user_id, analysis_id)

    if report is None:
        raise HTTPException(404, "Analysis not found.")
    return SavedSkillMatchResponse(analysis_id=analysis_id, **report.model_dump())
