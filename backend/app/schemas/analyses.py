from uuid import UUID

from pydantic import BaseModel, Field, computed_field


class AnalysisRequest(BaseModel):
    target_role: str = Field(min_length=2)
    job_description: str = Field(min_length=20)


class AnalysisPreviewResponse(BaseModel):
    target_role: str
    job_description_word_count: int


class ResumePreviewResponse(BaseModel):
    filename: str
    size_bytes: int
    text: str


class ScoreReason(BaseModel):
    title: str
    detail: str
    next_step: str


class RelatedSkillFinding(BaseModel):
    wording: str
    keywords: list[str]
    evidence: dict[str, str]


class SkillMatchResponse(BaseModel):
    target_role: str
    matched_skills: list[str]
    missing_skills: list[str]
    coverage_percent: float
    recommendations: list[str]
    match_evidence: dict[str, str] = Field(default_factory=dict)
    job_description: str | None = None
    semantic_score: float | None = None
    ats_score: float | None = None
    semantic_note: str | None = None
    related_skills: list[RelatedSkillFinding] = Field(default_factory=list)
    related_skills_note: str | None = None

    @computed_field
    @property
    def ats_reasons(self) -> list[ScoreReason]:
        reviewed = len(self.matched_skills) + len(self.missing_skills)
        reasons = [ScoreReason(
            title="Keyword coverage",
            detail=f"The résumé matched {len(self.matched_skills)} of {reviewed} reviewed skills.",
            next_step="Keep the reviewed skill list aligned with the real job requirements.",
        )]
        if self.missing_skills:
            reasons.append(ScoreReason(
                title="Skills the scan did not find",
                detail=", ".join(self.missing_skills) + ".",
                next_step="If you really used one of these skills, add a short example of what you did. Practise unfamiliar skills before claiming them.",
            ))
        if self.semantic_score is not None:
            reasons.append(ScoreReason(
                title="How closely the résumé and job description align",
                detail=f"AI comparison measured {self.semantic_score}% text similarity. This is a whole-text comparison.",
                next_step="Compare the job’s main duties with your own examples. Make similar work easy to find.",
            ))
        else:
            reasons.append(ScoreReason(
                title="Semantic score unavailable",
                detail=self.semantic_note or "An AI comparison was not saved for this report.",
                next_step="For a combined estimate, rerun the analysis with the job description and AI comparison enabled.",
            ))
        if self.ats_score is not None and self.semantic_score is not None:
            reasons.append(ScoreReason(
                title="How the combined estimate was calculated",
                detail=f"Keywords add {0.6 * self.coverage_percent:.1f} points. Text similarity adds {0.4 * self.semantic_score:.1f} points.",
                next_step="Use this estimate to decide what to revise. Employers may score applications differently.",
            ))
        return reasons


class SavedSkillMatchResponse(SkillMatchResponse):
    analysis_id: UUID
