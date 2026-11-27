from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from .ai_guidance import owned_report
from .auth import connect, current_user
from .rewrites import read_drafts
from ..repositories.artifacts import list_artifacts


router = APIRouter(prefix="/analyses", tags=["Final report"])


def compile_report(report, drafts, artifacts: dict) -> str:
    lines = [f"# Career Guide Report · {report.target_role}"]

    def section(title):
        lines.extend(["", f"## {title}", ""])

    def bullets(values):
        lines.extend(f"- {value}" for value in values)

    def list_items(values):
        for index, value in enumerate(values, 1):
            lines.append(f"{index}. {value}")

    def score(value):
        return f"{value}%" if value is not None else "Unavailable"

    section("Résumé evidence and ATS estimate")
    bullets([
        f"Combined ATS estimate: {score(report.ats_score)}",
        f"Keyword coverage: {score(report.coverage_percent)}",
        f"Semantic similarity: {score(report.semantic_score)}",
        "Missing skills: " + (", ".join(report.missing_skills) or "None"),
    ])
    lines.append("")
    bullets([
        f"{skill}: {report.match_evidence.get(skill, 'Evidence unavailable')}"
        for skill in report.matched_skills
    ] or ["No matched résumé evidence."])
    for reason in report.ats_reasons:
        lines.extend(["", f"### {reason.title}", reason.detail, f"Next step: {reason.next_step}"])
    if report.job_description:
        lines.extend(["", "### Job description", report.job_description])

    if report.related_skills or report.related_skills_note:
        section("Related keywords and résumé mentions")
        if report.related_skills_note:
            lines.append(report.related_skills_note)
        for finding in report.related_skills:
            lines.extend(["", f"### {finding.wording}"])
            bullets([f"{word} — résumé mention: {finding.evidence.get(word, 'none found')}" for word in finding.keywords])

    section("Skill gaps")
    gaps = artifacts.get("gaps", {}).get("guide")
    if gaps:
        lines.append(gaps["overview"])
        for gap in gaps["gaps"]:
            lines.extend(["", f"### {gap['skill']} · {gap['priority']}", gap["why_it_matters"]])
            list_items(gap["practice_steps"])
            lines.append(f"Completion check: {gap['completion_check']}")
    else:
        lines.append("Generate a skill gap analysis to add it here.")

    section("Résumé rewrites and review decisions")
    for draft in drafts:
        lines.extend(["", f"### {draft.status.title()}", f"Original: {draft.original}",
                      f"Suggested: {draft.suggested}"])
        if draft.reason:
            lines.append(f"Reason: {draft.reason}")
        if draft.approved_text:
            lines.append(f"Approved wording: {draft.approved_text}")
    if not drafts:
        lines.append("No résumé rewrites saved.")

    section("Interview preparation")
    interview = artifacts.get("interview")
    if interview:
        lines.extend([f"Question set: {interview['decision']}", interview["guide"]["overview"]])
        for number, question in enumerate(interview["guide"]["questions"], 1):
            lines.extend([
                "", f"### {number}. {question['difficulty']} · {question['topic']}",
                question["question"], f"Follow-up: {question['follow_up']}",
                f"Interviewer focus: {question['interviewer_focus']}",
                "Points to cover:",
            ])
            list_items(question["answer_outline"])
            lines.append(f"Common mistake: {question['common_mistake']}")
    else:
        lines.append("No interview question set saved.")
    for key, item in artifacts.items():
        if key.startswith("feedback:"):
            feedback = item["feedback"]
            lines.extend(["", "### Practice feedback", item["question"],
                          f"Your answer: {item['answer']}", "What went well:"])
            bullets(feedback["strengths"] or ["No strengths listed."])
            lines.append("What to improve:")
            bullets(feedback["improvements"])
            lines.append(f"Next question: {feedback['next_question']}")

    section("Interview doubts and explanations")
    doubts = [item for key, item in artifacts.items() if key.startswith("doubt:")]
    for item in doubts:
        answer = item["answer"]
        lines.extend(["", f"### {item['doubt']}"])
        if item["question"]:
            lines.append(f"Related interview question: {item['question']}")
        lines.append(answer["short_answer"])
        list_items(answer["explanation"])
        lines.extend([f"Example: {answer['worked_example']}",
                      f"Common mistake: {answer['common_mistake']}", f"Self-check: {answer['self_check']}"])
    if not doubts:
        lines.append("No doubts saved.")

    section("Market intelligence")
    market = artifacts.get("market")
    if market:
        lines.append(f"Retrieved: {market['market_retrieved_at']}")
        for field in ("search_note", "error"):
            if market.get(field):
                lines.append(market[field])
        guide = market.get("guide")
        if guide:
            lines.append(guide["overview"])
            for item in guide["insights"]:
                refs = ", ".join(str(number) for number in item["source_numbers"])
                lines.extend(["", f"### {item['finding']}", item["why_it_matters"], f"Sources: {refs}"])
        list_items([f"{item['title']} — {item['url']}\n   {item['excerpt']}" for item in market["sources"]])
    else:
        lines.append("No independent market search saved. Check roadmap sources below if applicable.")

    section("Four-week career roadmap")
    plan = artifacts.get("roadmap")
    if plan:
        for field in ("ai_briefing", "ai_note", "market_note"):
            if plan.get(field):
                lines.append(plan[field])
        for week in plan["weeks"]:
            lines.extend(["", f"### Week {week['week']} · {week['focus']}"])
            list_items(week["actions"])
            lines.append(f"Milestone: {week['milestone']}")
            if week.get("example"):
                lines.append(f"Example outcome: {week['example']}")
        bullets([f"{source['title']} — {source['url']}" for source in plan.get("market_sources", [])])
    else:
        lines.append("Build your roadmap to add it here.")

    return "\n".join(lines) + "\n"


@router.get("/{analysis_id}/final-report")
def final_report(analysis_id: UUID, user_id: Annotated[UUID, Depends(current_user)]) -> dict:
    with connect() as db:
        report = owned_report(db, user_id, analysis_id)
        drafts = read_drafts(db, analysis_id)
        artifacts = list_artifacts(db, analysis_id)
    return {"content": compile_report(report, drafts, artifacts)}
