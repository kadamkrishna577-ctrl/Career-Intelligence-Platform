import { type ReactNode, useCallback, useEffect, useRef, useState } from "react";
import { ApiError, request } from "./api";
import Typewriter from "./Typewriter";

export type ToolPage = "gaps" | "rewrites" | "interview" | "market" | "plan" | "final";

type Props = {
  analysisId: string;
  token: string;
  page: ToolPage | null;
  onExpired: () => void;
};

type GapGuide = {
  overview: string;
  gaps: {
    skill: string;
    priority: string;
    why_it_matters: string;
    practice_steps: string[];
    completion_check: string;
  }[];
};

type InterviewGuide = {
  overview: string;
  questions: {
    difficulty: "Easy" | "Medium" | "Hard";
    topic: string;
    question: string;
    follow_up: string;
    interviewer_focus: string;
    answer_outline: string[];
    common_mistake: string;
  }[];
};

type InterviewSession = {
  set_id: string;
  decision: "pending" | "approved" | "rejected";
  guide: InterviewGuide;
};

type Draft = {
  rewrite_id: string;
  original: string;
  suggested: string;
  approved_text: string | null;
  reason?: string | null;
  status: "pending" | "approved" | "rejected";
};

type Source = { title: string; url: string; excerpt: string };
type Feedback = { strengths: string[]; improvements: string[]; next_question: string };

type DoubtRecord = {
  doubt: string;
  question: string | null;
  answer: {
    short_answer: string;
    explanation: string[];
    worked_example: string;
    common_mistake: string;
    self_check: string;
  };
};

type SavedFeedback = {
  set_id: string;
  question_number: number;
  answer: string;
  feedback: Feedback;
};

type Market = {
  market_retrieved_at: string;
  sources: Source[];
  search_note?: string;
  error?: string;
  guide?: {
    overview: string;
    insights: { finding: string; why_it_matters: string; source_numbers: number[] }[];
  };
};

type Plan = {
  weeks: { week: number; focus: string; actions: string[]; milestone: string; example?: string | null }[];
  market_note: string;
  market_sources: Source[];
  ai_briefing?: string | null;
  ai_note?: string | null;
};

function Sources({ sources }: { sources: Source[] }) {
  return (
    <ol className="source-list">
      {sources.map((source) => (
        <li key={source.url}>
          <a href={source.url} target="_blank" rel="noreferrer">{source.title}</a>
          <p>{source.excerpt}</p>
        </li>
      ))}
    </ol>
  );
}

function Steps({ items }: { items: string[] }) {
  return <ol className="steps">{items.map((item, index) => <li key={index}>{item}</li>)}</ol>;
}

function ReportPreview({ content }: { content: string }) {
  return (
    <article className="surface report-preview">
      {content.split("\n").map((line, index) => {
        if (line.startsWith("### ")) return <h4 key={index}>{line.slice(4)}</h4>;
        if (line.startsWith("## ")) return <h3 key={index}>{line.slice(3)}</h3>;
        if (line.startsWith("# ")) return <h2 key={index}>{line.slice(2)}</h2>;
        if (!line.trim()) return null;
        return <p key={index}>{line.startsWith("- ") ? `• ${line.slice(2)}` : line}</p>;
      })}
    </article>
  );
}

function DraftEditor({ draft, busy, onApprove, onReject, onFinishTyping, waitingToType }: {
  draft: Draft;
  busy: boolean;
  onApprove: (id: string, text: string) => void;
  onReject: (id: string) => void;
  onFinishTyping?: () => void;
  waitingToType: boolean;
}) {
  const [text, setText] = useState(draft.approved_text ?? draft.suggested);
  return (
    <article className="result-card">
      <div className="form-grid">
        <div><h3>Original bullet</h3><p>{draft.original}</p></div>
        <div><h3>Suggested rewrite</h3><p>{waitingToType ? null : onFinishTyping
          ? <Typewriter onFinish={onFinishTyping}>{draft.suggested}</Typewriter> : draft.suggested}</p></div>
      </div>
      {draft.reason && <p><strong>Why this line was flagged:</strong> {draft.reason}</p>}
      <label>Final wording
        <textarea rows={3} maxLength={2000} value={text} onChange={(event) => setText(event.target.value)} />
      </label>
      <div className="actions">
        <button className="primary" disabled={busy || text.trim().length < 5 || text.trim() === draft.approved_text}
          onClick={() => onApprove(draft.rewrite_id, text.trim())}>Approve wording</button>
        <button disabled={busy || draft.status === "rejected"} onClick={() => onReject(draft.rewrite_id)}>Reject draft</button>
        <span className="pill">{draft.status === "pending" ? "Awaiting review" : draft.status === "approved" ? "Approved" : "Rejected"}</span>
      </div>
    </article>
  );
}

export default function CareerGuidance({ analysisId, token, page, onExpired }: Props) {
  const [gapGuide, setGapGuide] = useState<GapGuide>();
  const [interview, setInterview] = useState<InterviewSession>();
  const [resumeFile, setResumeFile] = useState<File>();
  const [scanNote, setScanNote] = useState("");
  const [doubt, setDoubt] = useState("");
  const [doubtQuestion, setDoubtQuestion] = useState("");
  const [doubts, setDoubts] = useState<DoubtRecord[]>([]);
  const [finalReport, setFinalReport] = useState("");
  const [loadingSaved, setLoadingSaved] = useState(true);
  const [reveal, setReveal] = useState<string>();
  const [typingDrafts, setTypingDrafts] = useState<string[]>([]);
  const finishDraft = useCallback(() => setTypingDrafts((ids) => ids.slice(1)), []);
  const finishTyping = useCallback(() => setReveal(undefined), []);
  const [restoreError, setRestoreError] = useState("");
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [feedback, setFeedback] = useState<Record<string, Feedback>>({});
  const [drafts, setDrafts] = useState<Draft[]>([]);
  const [original, setOriginal] = useState("");
  const [region, setRegion] = useState("India");
  const [market, setMarket] = useState<Market>();
  const [plan, setPlan] = useState<Plan>();
  const [includeMarket, setIncludeMarket] = useState(false);
  const [includeAi, setIncludeAi] = useState(true);
  const [pending, setPending] = useState<{ page: ToolPage; label: string }>();
  const [failure, setFailure] = useState<{ page: ToolPage; message: string }>();
  const lifetime = useRef<AbortController | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    lifetime.current = controller;
    const prefix = `/analyses/${encodeURIComponent(analysisId)}`;
    async function restore() {
      try {
        const [saved, savedDrafts] = await Promise.all([
          request<Record<string, unknown>>(`${prefix}/tool-results`, { signal: controller.signal }, token),
          request<Draft[]>(`${prefix}/rewrites`, { signal: controller.signal }, token),
        ]);
        if (controller.signal.aborted) return;
        const session = saved.interview as InterviewSession | undefined;
        setDrafts(savedDrafts);
        setGapGuide((saved.gaps as { guide: GapGuide } | undefined)?.guide);
        setInterview(session);
        setMarket(saved.market as Market | undefined);
        setPlan(saved.roadmap as Plan | undefined);
        setDoubts(Object.entries(saved).filter(([key]) => key.startsWith("doubt:")).map(([, value]) => value as DoubtRecord));
        const sessions = Object.entries(saved).filter(([key]) => key.startsWith("feedback:"))
          .map(([, value]) => value as SavedFeedback).filter((entry) => entry.set_id === session?.set_id);
        setAnswers(Object.fromEntries(sessions.map((entry) => [entry.question_number, entry.answer])));
        setFeedback(Object.fromEntries(sessions.map((entry) => [entry.question_number, entry.feedback])));
      } catch (error) {
        if (!controller.signal.aborted) setRestoreError(error instanceof Error ? error.message : "Could not load saved results.");
      } finally {
        if (!controller.signal.aborted) setLoadingSaved(false);
      }
    }
    void restore();
    return () => controller.abort();
  }, [analysisId, token]);

  const locked = Boolean(pending) || loadingSaved;

  function call<T>(path: string, method = "GET", body?: object) {
    return request<T>(`/analyses/${encodeURIComponent(analysisId)}${path}`, {
      method,
      body: body instanceof FormData ? body : body === undefined ? undefined : JSON.stringify(body),
      headers: body === undefined || body instanceof FormData ? undefined : { "Content-Type": "application/json" },
      signal: lifetime.current?.signal,
    }, token);
  }

  async function run(label: string, action: () => Promise<void>) {
    if (!page || locked) return;
    const signal = lifetime.current?.signal;
    setPending({ page, label });
    setFailure(undefined);
    try {
      await action();
      if (page !== "final") setFinalReport("");
    } catch (error) {
      if (signal?.aborted) return;
      if (error instanceof ApiError && error.status === 401) onExpired();
      else setFailure({ page, message: error instanceof Error ? error.message : "The request failed." });
    } finally {
      if (!signal?.aborted) setPending(undefined);
    }
  }

  if (!page) return null;

  function response(key: string, content: ReactNode) {
    return <Typewriter key={key} active={reveal === key} onFinish={finishTyping}>{content}</Typewriter>;
  }

  return (
    <section className="tool-page" aria-busy={loadingSaved || pending?.page === page}>
      {loadingSaved && <p role="status">Opening saved results…</p>}
      {restoreError && <p role="alert">{restoreError}</p>}
      {pending?.page === page && <p className="status-banner" role="status">{pending.label}…</p>}
      {pending && pending.page !== page && <p role="status">A request is running on another page.</p>}
      {failure?.page === page && <p role="alert">{failure.message.replaceAll("Gemini", "AI provider")}</p>}

      {page === "gaps" && <>
        <div className="surface tool-intro">
          <p>Get a practice project for each priority gap, with steps and a clear finish line.</p>
          <button type="button" className="primary" disabled={locked} onClick={() => void run("Writing your gap analysis", async () => {
            setGapGuide((await call<{ guide: GapGuide }>("/ai/gaps", "POST")).guide);
            setReveal("gaps");
          })}>Generate gap analysis</button>
        </div>
        {gapGuide && response("gaps", <><p className="overview">{gapGuide.overview}</p>
        {gapGuide.gaps.map((gap) => (
          <article className="result-card" key={gap.skill}>
            <div className="card-heading"><h3>{gap.skill}</h3><span className="pill">{gap.priority}</span></div>
            <h4>Why it matters</h4><p>{gap.why_it_matters}</p>
            <h4>What to practise</h4>{Steps({ items: gap.practice_steps })}
            <h4>How to check your work</h4><p>{gap.completion_check}</p>
          </article>
        ))}</>)}
      </>}

      {page === "rewrites" && <>
        <div className="surface tool-intro">
          <h3>Find bullets to improve</h3>
          <p>Upload your résumé PDF. Career Guide reviews selected lines for clarity and drafts replacements for weak bullets. Review each suggestion before using it.</p>
          <label>Résumé PDF<input type="file" accept=".pdf" onChange={(event) => setResumeFile(event.target.files?.[0])} /></label>
          <div className="actions"><button className="primary" disabled={locked || !resumeFile}
            onClick={() => void run("Scanning your résumé", async () => {
              if (!resumeFile) return;
              const form = new FormData();
              form.append("file", resumeFile);
              const scan = await call<{ lines_reviewed: number; drafts: Draft[] }>("/rewrites/scan", "POST", form);
              setDrafts(await call<Draft[]>("/rewrites"));
              setTypingDrafts(scan.drafts.map((draft) => draft.rewrite_id));
              setScanNote(`Reviewed ${scan.lines_reviewed} lines and found ${scan.drafts.length} suggestions.`);
            })}>Scan résumé and draft improvements</button></div>
          {scanNote && <p role="status">{scanNote}</p>}
        </div>
        <div className="surface tool-intro">
          <h3>Rewrite a specific bullet</h3>
          <p>Polish one real achievement. Career Guide uses the bullet and your target role. Review the draft before approving it.</p>
          <label>Original résumé bullet
            <textarea rows={4} maxLength={2000} value={original} onChange={(event) => setOriginal(event.target.value)} />
          </label>
          <div className="actions">
            <button className="primary" disabled={locked || original.trim().length < 5}
              onClick={() => void run("Drafting your rewrite", async () => {
                const draft = await call<Draft>("/rewrites", "POST", { original: original.trim() });
                setDrafts((previous) => [draft, ...previous]);
                setTypingDrafts([draft.rewrite_id]);
                setOriginal("");
              })}>Generate rewrite</button>
            <button disabled={locked} onClick={() => void run("Loading saved drafts", async () => {
              const saved = await call<Draft[]>("/rewrites");
              setDrafts(saved);
              if (!saved.length) setFailure({ page, message: "This report has no saved drafts yet." });
            })}>Load saved drafts</button>
          </div>
        </div>
        {drafts.map((draft) => <DraftEditor key={draft.rewrite_id} draft={draft} busy={locked}
          onFinishTyping={typingDrafts[0] === draft.rewrite_id ? finishDraft : undefined} waitingToType={typingDrafts.indexOf(draft.rewrite_id) > 0} onApprove={(id, text) => {
          void run("Saving approved wording", async () => {
            const saved = await call<Draft>(`/rewrites/${encodeURIComponent(id)}/approval`, "PUT", { approved_text: text });
            setDrafts((previous) => previous.map((item) => item.rewrite_id === id ? saved : item));
            setPlan(undefined);
            });
        }} onReject={(id) => {
          void run("Saving rejection", async () => {
            const saved = await call<Draft>(`/rewrites/${encodeURIComponent(id)}/rejection`, "PUT");
            setDrafts((previous) => previous.map((item) => item.rewrite_id === id ? saved : item));
            setPlan(undefined);
          });
        }} />)}
      </>}

      {page === "interview" && <>
        <div className="surface tool-intro">
          <p>Get ten questions from easy to hard. Review the set, then approve it to practise with practice feedback. You can ask for an explanation at any time.</p>
          <button className="primary" disabled={locked} onClick={() => void run("Preparing interview questions", async () => {
            setInterview(await call<InterviewSession>("/ai/interview", "POST"));
            setReveal("interview");
            setDoubtQuestion("");
            setAnswers({});
            setFeedback({});
          })}>{interview ? "Generate fresh questions" : "Generate interview questions"}</button>
        </div>
        {interview && <div className="surface">
          <p>{interview.guide.overview}</p>
          <table className="interview-summary">
            <caption>Practice progress</caption>
            <thead><tr><th scope="col">Difficulty</th><th scope="col">Questions</th><th scope="col">With feedback</th></tr></thead>
            <tbody>{["Easy", "Medium", "Hard"].map((level) => {
              const questions = interview.guide.questions.flatMap((item, index) => item.difficulty === level ? [index + 1] : []);
              const answered = questions.filter((number) => Boolean(feedback[number])).length;
              return <tr key={level}><th scope="row">{level}</th><td>{questions.length}</td><td>{answered}</td></tr>;
            })}</tbody>
          </table>
          <p role="status">Question set: {interview.decision === "pending" ? "awaiting your review" : interview.decision}</p>
          <div className="actions">
            {(["approved", "rejected"] as const).map((decision) => (
              <button key={decision} className={decision === "approved" ? "primary" : undefined}
                disabled={locked || interview.decision === decision}
                onClick={() => void run("Saving your decision", async () => {
                  setInterview(await call<InterviewSession>("/interview-review", "PUT", { set_id: interview.set_id, decision }));
                })}>{decision === "approved" ? "Approve question set" : "Reject question set"}</button>
            ))}
          </div>
        </div>}
        <details className="surface">
          <summary>Ask the doubt-solving agent</summary>
          <label>Your question<textarea rows={3} maxLength={1500} value={doubt} onChange={(event) => setDoubt(event.target.value)} /></label>
          {interview && <label>Related question (optional)
            <select value={doubtQuestion} onChange={(event) => setDoubtQuestion(event.target.value)}>
              <option value="">General doubt</option>
              {interview.guide.questions.map((item, index) => <option key={item.question} value={index + 1}>{index + 1}. {item.topic}</option>)}
            </select>
          </label>}
          <div className="actions"><button className="primary" disabled={locked || doubt.trim().length < 5}
            onClick={() => void run("Explaining your doubt", async () => {
              const record = await call<DoubtRecord>("/interview-doubts", "POST", {
                doubt: doubt.trim(), set_id: interview?.set_id,
                question_number: doubtQuestion ? Number(doubtQuestion) : undefined,
              });
              setDoubts((previous) => [...previous, record]);
              setReveal(`doubt:${doubts.length}`);
              setDoubt("");
            })}>Explain this</button></div>
          {doubts.map((item, index) => <article className="answer-guide" key={index}>
            <h3>{item.doubt}</h3>
            {response(`doubt:${index}`, <><p>{item.answer.short_answer}</p><h4>Step by step</h4>{Steps({ items: item.answer.explanation })}
            <h4>Example</h4><p>{item.answer.worked_example}</p>
            <h4>Common mistake</h4><p>{item.answer.common_mistake}</p>
            <h4>Check your understanding</h4><p>{item.answer.self_check}</p></>)}
          </article>)}
        </details>
        {interview && response("interview", interview.guide.questions.map((item, index) => (
          <article className="result-card" key={item.question}>
            <span className="pill">{item.difficulty}</span> <span className="pill">{item.topic}</span>
            <h3>{index + 1}. {item.question}</h3>
            <h4>Follow-up question</h4><p>{item.follow_up}</p>
            <details className="answer-guide" data-static onToggle={(event) => {
              if (event.currentTarget.open) setReveal(`answer:${index}`);
            }}>
              <summary>Open answer guide</summary>
              {response(`answer:${index}`, <>
              <h4>What the interviewer is checking</h4><p>{item.interviewer_focus}</p>
              <h4>Points to cover</h4>{Steps({ items: item.answer_outline })}
              <h4>Common mistake</h4><p>{item.common_mistake}</p></>)}
            </details>
            {interview.decision === "approved" && <details className="answer-guide" data-static>
              <summary>Practise your answer</summary>
              <label>Your answer
                <textarea rows={4} maxLength={5000} value={answers[index + 1] ?? ""}
                  onChange={(event) => setAnswers((previous) => ({ ...previous, [index + 1]: event.target.value }))} />
              </label>
              <div className="actions">
                <button disabled={locked || (answers[index + 1]?.trim().length ?? 0) < 10}
                  onClick={() => void run("Reviewing your answer", async () => {
                    const result = await call<Feedback>("/interview-feedback", "POST", {
                      set_id: interview.set_id,
                      question_number: index + 1,
                      answer: answers[index + 1].trim(),
                    });
                    setFeedback((previous) => ({ ...previous, [index + 1]: result }));
                    setReveal(`feedback:${index + 1}`);
                  })}>Get Gemini feedback</button>
              </div>
              {feedback[index + 1] && response(`feedback:${index + 1}`, <>
                {feedback[index + 1].strengths.length > 0 && <><h4>What went well</h4>
                  {Steps({ items: feedback[index + 1].strengths })}</>}
                <h4>What to improve</h4>{Steps({ items: feedback[index + 1].improvements })}
                <h4>Try this follow-up</h4><p>{feedback[index + 1].next_question}</p>
              </>)}
            </details>}
          </article>
        )))}
      </>}

      {page === "market" && <>
        <div className="surface tool-intro">
          <p>Find relevant listings with Tavily and read a Career Guide summary with links to the sources.</p>
          <label>Job location<input value={region} maxLength={80} onChange={(event) => setRegion(event.target.value)} /></label>
          <div className="actions"><button className="primary" disabled={locked || region.trim().length < 2}
            onClick={() => void run("Searching listings and preparing a summary", async () => {
              setMarket(await call<Market>(`/ai/market?location=${encodeURIComponent(region.trim())}`, "POST"));
              setReveal("market");
            })}>Search job market</button></div>
        </div>
        {market && <div className="surface">
          <p className="subtle">Retrieved {new Date(market.market_retrieved_at).toLocaleString()}</p>
          {market.search_note && <p role="status">{market.search_note}</p>}
          {market.error && <p role="status">{market.error.replaceAll("Gemini", "AI provider")} Search sources are available below.</p>}
          {market.guide && response("market", <><p>{market.guide.overview}</p>
          {market.guide.insights.map((item, index) => (
            <article className="market-insight" key={index}>
              <h3>{item.finding}</h3>
              <p>{item.why_it_matters}</p>
              <p className="citations">{item.source_numbers.map((number) => (
                <a className="pill" key={number} href={market.sources[number - 1]?.url}
                  target="_blank" rel="noreferrer">Source {number}</a>
              ))}</p>
            </article>
          ))}
          </>)}
          {market.sources.length > 0 && <><h3>Search sources</h3><Sources sources={market.sources} /></>}
        </div>}
      </>}

      {page === "plan" && <>
        <div className="surface tool-intro">
          <p>Turn your skill gaps, interview practice, and approved wording into four weeks of work.</p>
          <label className="check-row"><input type="checkbox" checked={includeAi}
            onChange={(event) => setIncludeAi(event.target.checked)} /> Add AI coaching</label>
          <label className="check-row"><input type="checkbox" checked={includeMarket}
            onChange={(event) => setIncludeMarket(event.target.checked)} /> Include live market sources</label>
          {includeMarket && <label>Job location<input value={region} maxLength={80}
            onChange={(event) => setRegion(event.target.value)} /></label>}
          <div className="actions"><button className="primary" disabled={locked || (includeMarket && region.trim().length < 2)}
            onClick={() => void run("Building your roadmap", async () => {
              const query = new URLSearchParams({
                include_ai: String(includeAi),
                include_market: String(includeMarket),
                location: includeMarket ? region.trim() : "India",
              });
              setPlan(await call<Plan>(`/career-plan?${query}`, "POST"));
              setReveal("plan");
            })}>Build my roadmap</button></div>
        </div>
        {plan && response("plan", <>{plan.ai_briefing && <article className="result-card coaching"><h3>Gemini coaching</h3><p>{plan.ai_briefing}</p></article>}
        {plan?.ai_note && <p role="status">{plan.ai_note.replaceAll("Gemini", "AI provider")}</p>}
        {plan.weeks.map((week) => <article className="result-card" key={week.week}>
          <span className="pill">Week {week.week}</span><h3>{week.focus}</h3>
          {Steps({ items: week.actions })}<h4>Milestone</h4><p>{week.milestone}</p>
          {week.example && <><h4>Example outcome</h4><p>{week.example}</p></>}
        </article>)}
        </>)}
        {plan && <p className="subtle">{plan.market_note}</p>}
        {plan && plan.market_sources.length > 0 && <section className="surface"><h3>Market sources</h3><Sources sources={plan.market_sources} /></section>}
      </>}
      {page === "final" && <>
        <div className="surface tool-intro">
          <p>Read and download your saved ATS findings, gaps, rewrite decisions, interview questions, practice feedback, doubts, market sources, and roadmap.</p>
          <div className="actions">
            <button className="primary" disabled={locked} onClick={() => void run("Assembling your report", async () => {
              setFinalReport((await call<{ content: string }>("/final-report")).content);
              setReveal("final");
            })}>Build final report</button>
            <button disabled={!finalReport || locked} onClick={() => {
              const url = URL.createObjectURL(new Blob([finalReport], { type: "text/markdown;charset=utf-8" }));
              const link = document.createElement("a");
              link.href = url;
              link.download = `career-guide-${analysisId}.md`;
              link.click();
              window.setTimeout(() => URL.revokeObjectURL(url), 1000);
            }}>Download full report</button>
          </div>
        </div>
        {finalReport && response("final", ReportPreview({ content: finalReport }))}
      </>}
    </section>
  );
}
