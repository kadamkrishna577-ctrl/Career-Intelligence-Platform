import CareerGuidance, { type ToolPage } from "./CareerGuidance";
import ScoreBreakdown from "./ScoreBreakdown";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  ApiError,
  createReport,
  getHistory,
  getReport,
  login,
  logout,
  register,
  type HistoryEntry,
  type Report,
} from "./api";
import { suggestSkills } from "./skillSuggestions";

const pages = [
  ["new", "New analysis"],
  ["ats", "ATS score"],
  ["gaps", "Skill gaps"],
  ["rewrites", "Résumé studio"],
  ["interview", "Interview prep"],
  ["market", "Market intelligence"],
  ["plan", "Career roadmap"],
  ["final", "Final report"],
  ["history", "Saved reports"],
] as const;

type Page = typeof pages[number][0];

function currentPage(): Page {
  const name = window.location.hash.replace(/^#\/?/, "");
  return pages.find(([id]) => id === name)?.[0]
    ?? (new URLSearchParams(window.location.search).has("analysis") ? "ats" : "new");
}

const sessionKey = "career-intelligence:session";

function messageOf(error: unknown): string {
  return error instanceof Error ? error.message : "Something went wrong.";
}

function setReportUrl(id?: string) {
  const url = new URL(window.location.href);
  if (id) url.searchParams.set("analysis", id);
  else url.searchParams.delete("analysis");
  window.history.replaceState(null, "", url);
}

export default function App() {
  const [token, setToken] = useState(() => sessionStorage.getItem(sessionKey) ?? "");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    // Remove the old shared list of report titles from Part 13.
    localStorage.removeItem("career-intelligence:recent-reports:v1");
  }, []);

  function startSession(value: string) {
    sessionStorage.setItem(sessionKey, value);
    setNotice("");
    setToken(value);
  }

  const endSession = useCallback((message: string) => {
    sessionStorage.removeItem(sessionKey);
    setReportUrl();
    setToken("");
    setNotice(message);
  }, []);

  return (
    <main className={token ? "workspace" : "welcome"}>
      <header className="brand">
        <span className="brand-mark" aria-hidden="true">CI</span>
        <h1>Career Guide Platform</h1>
      </header>
      {token ? (
        <Dashboard key={token} token={token} onEndSession={endSession} />
      ) : (
        <AccountForm notice={notice} onLogin={startSession} />
      )}
    </main>
  );
}

function AccountForm({
  notice,
  onLogin,
}: {
  notice: string;
  onLogin: (token: string) => void;
}) {
  const [creating, setCreating] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const username = String(form.get("username")).trim();
    const password = String(form.get("password"));

    setBusy(true);
    setError("");
    try {
      if (creating) {
        await register(username, password);
        setCreating(false);
      }
      const session = await login(username, password);
      onLogin(session.access_token);
    } catch (err) {
      setError(messageOf(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="account-card">
      <h2>{creating ? "Create an account" : "Sign in"}</h2>
      {notice && <p role="status">{notice}</p>}

      <p>
        <label>
          Username
          <input name="username" required minLength={3} maxLength={50}
            pattern="[a-zA-Z0-9_]+" autoComplete="username" />
        </label>
      </p>
      <p>
        <label>
          Password (at least 12 characters)
          <input name="password" type="password" required minLength={12}
            maxLength={128} autoComplete={creating ? "new-password" : "current-password"} />
        </label>
      </p>

      {error && <p role="alert">{error}</p>}
      <button type="submit" disabled={busy}>
        {busy ? "Please wait…" : creating ? "Create account and sign in" : "Sign in"}
      </button>{" "}
      <button type="button" disabled={busy} onClick={() => {
        setCreating(!creating);
        setError("");
      }}>
        {creating ? "Use an existing account" : "Create an account"}
      </button>
    </form>
  );
}

function Dashboard({
  token,
  onEndSession,
}: {
  token: string;
  onEndSession: (message: string) => void;
}) {
  const [page, setPage] = useState(currentPage);
  const [semantic, setSemantic] = useState(false);
  useEffect(() => {
    const syncPage = () => setPage(currentPage());
    window.addEventListener("hashchange", syncPage);
    return () => window.removeEventListener("hashchange", syncPage);
  }, []);

  const [history, setHistory] = useState<HistoryEntry[]>([]);
  const [report, setReport] = useState<Report | null>(null);
  const [description, setDescription] = useState("");
  const [skills, setSkills] = useState("");
  const [hint, setHint] = useState("");
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    const signal = controller.signal;

    async function load() {
      try {
        const entries = await getHistory(token, signal);
        if (signal.aborted) return;
        setHistory(entries);

        const id = new URLSearchParams(window.location.search).get("analysis");
        if (id) {
          const saved = await getReport(token, id, signal);
          if (!signal.aborted) setReport(saved);
        }
      } catch (err) {
        if (signal.aborted) return;
        if (err instanceof ApiError && err.status === 401) {
          onEndSession("Your session expired. Please sign in again.");
        } else {
          setError(messageOf(err));
        }
      } finally {
        if (!signal.aborted) setBusy(false);
      }
    }

    void load();
    return () => controller.abort();
  }, [token, onEndSession]);

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        onEndSession("Your session expired. Please sign in again.");
      } else {
        setError(messageOf(err));
      }
    } finally {
      setBusy(false);
    }
  }

  function showReport(saved: Report) {
    setReport(saved);
    setReportUrl(saved.analysis_id);
    window.location.hash = "/ats";
    setPage("ats");
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    void run(async () => {
      const saved = await createReport(token, form);
      showReport(saved);
      setHistory(await getHistory(token));
    });
  }

  function addSuggestions() {
    const existing = skills.split(",").map((s) => s.trim()).filter(Boolean);
    const seen = new Set(existing.map((s) => s.toLowerCase()));
    const additions = suggestSkills(description).filter((s) => !seen.has(s.toLowerCase()));
    setSkills([...existing, ...additions].join(", "));
    setHint(additions.length
      ? `Added ${additions.length} skill(s). Review the list below.`
      : "No new suggestions. You can enter skills below.");
  }

  const toolPage = page === "new" || page === "ats" || page === "history" ? null : page as ToolPage;

  return (
    <div className="dashboard">
      <aside className="sidebar">
        <label className="mobile-nav">
          <span className="sr-only">Career tools</span>
          <select value={page} onChange={(event) => { window.location.hash = `/${event.target.value}`; }}>
            {pages.map(([id, label]) => <option key={id} value={id}>{label}</option>)}
          </select>
        </label>
        <nav aria-label="Career tools">
          {pages.map(([id, label]) => (
            <a key={id} href={`#/${id}`} aria-current={page === id ? "page" : undefined}>{label}</a>
          ))}
        </nav>
        <button className="quiet" disabled={busy} onClick={() => void run(async () => {
          await logout(token);
          onEndSession("You have signed out.");
        })}>Sign out</button>
      </aside>
      <div className="page-content">
        <header className="page-banner">
          <h2>{pages.find(([id]) => id === page)?.[1]}</h2>
          <p>{report?.target_role ?? "Upload a résumé and add the role you’re applying for."}</p>
        </header>
        {busy && <p role="status">Loading…</p>}
        {error && <p role="alert">{error}</p>}
        {page === "new" && (
          <form onSubmit={submit} className="analysis-form">
            <div className="form-grid">
              <label>Target role<input name="target_role" minLength={2} maxLength={180} required placeholder="Backend Developer" /></label>
              <label>Résumé PDF (up to 5 MiB)<input name="file" type="file" accept=".pdf" required /></label>
            </div>
            <p><label>Job description
              <textarea name="job_description" rows={6} maxLength={7000} value={description}
                placeholder="Paste the key responsibilities and requirements." onChange={(e) => setDescription(e.target.value)} />
            </label></p>
            <button type="button" disabled={busy || !description.trim()}
              onClick={addSuggestions}>Suggest skills</button>
            {hint && <p role="status">{hint}</p>}
            <p><label>Skills to score (comma-separated)
              <textarea name="required_skills" value={skills} required={description.trim().length < 20} placeholder="Python, PostgreSQL, Docker"
                onChange={(e) => setSkills(e.target.value)} />
            </label></p>
            <p><label className="check-row">
              <input name="include_semantic" value="true" type="checkbox" checked={semantic}
                disabled={description.trim().length < 20} onChange={(e) => setSemantic(e.target.checked)} />
              Use AI to compare résumé text with the job description
            </label></p>
            {description.trim().length >= 20 && <label className="check-row" key="related-skills">
              <input name="include_related" value="true" type="checkbox" defaultChecked />
              Find related technical keywords and check my résumé
            </label>}
            <button type="submit" disabled={busy}>Analyze résumé</button>
          </form>
        )}

        {page === "ats" && report && (
          <div className="ats-report">
            <div className="metric-grid">
              <Metric label="Estimated ATS score" value={report.ats_score} />
              <Metric label="Keyword coverage" value={report.matched_skills.length + report.missing_skills.length ? report.coverage_percent : null} />
              <Metric label="Semantic similarity" value={report.semantic_score} />
            </div>
            <ScoreBreakdown report={report} />
            <section className="surface">
              {report.semantic_note && <p role="status">{report.semantic_note}</p>}
              <p className="subtle">The estimate combines 60% keyword coverage and 40% semantic similarity when both are available. Keyword coverage is based on the skills you reviewed. Employers may score applications differently.</p>
              {report.semantic_score == null && <p>To get the combined score, run a new analysis with a job description and enable AI comparison.</p>}
              <h3>What affected your score</h3>
              <div className="score-reasons">
                {report.ats_reasons?.map((reason) => (
                  <article key={reason.title}>
                    <h4>{reason.title}</h4>
                    <p>{reason.detail}</p>
                    <p><strong>Next step:</strong> {reason.next_step}</p>
                  </article>
                ))}
              </div>
              <h3>Matched skills and résumé evidence</h3>
              {report.matched_skills.length === 0 ? <p>No reviewed skills matched.</p> : (
                <table>
                  <thead><tr><th>Skill</th><th>Text found</th></tr></thead>
                  <tbody>{report.matched_skills.map((skill) => (
                    <tr key={skill}><td>{skill}</td><td>{report.match_evidence?.[skill] ?? "Evidence unavailable"}</td></tr>
                  ))}</tbody>
                </table>
              )}
              {(!!report.related_skills?.length || report.related_skills_note) && <section>
                <h3>Related technical keywords</h3>
                <p>These are possible ways to demonstrate a broad requirement. They are separate from keyword coverage.</p>
                {report.related_skills_note && <p role="status">{report.related_skills_note}</p>}
                {report.related_skills?.map((item) => <article key={item.wording}>
                  <h4>{item.wording}</h4>
                  <ul>{item.keywords.map((word) => <li key={word}>
                    {word} — {item.evidence[word] ? `Résumé mention: ${item.evidence[word]}` : "No résumé mention found"}
                  </li>)}</ul>
                </article>)}
              </section>}
              <h3>Skills to review</h3>
              <div className="chips">{report.missing_skills.length
                ? report.missing_skills.map((skill) => <span key={skill}>{skill}</span>)
                : <span>None</span>}</div>
              <div className="actions">
                <a className="primary-link" href="#/gaps">Open skill gaps</a>
                <a className="primary-link secondary-link" href="#/final">Open full report</a>
              </div>
            </section>
          </div>
        )}

        {!report && (page === "ats" || toolPage) && !busy && (
          <section className="surface empty"><p>Open a saved report or start a new analysis to use this tool.</p>
            <a className="primary-link" href="#/new">New analysis</a>{" "}
            <a href="#/history">Saved reports</a>
          </section>
        )}
        {report && <CareerGuidance key={report.analysis_id} analysisId={report.analysis_id}
          page={toolPage} token={token} onExpired={() => onEndSession("Your session expired. Please sign in again.")} />}
        {page === "history" && (
          <section className="history">
            {history.length === 0 && !busy && !error && <p>No saved reports yet.</p>}
            <ul>{history.map((entry) => (
              <li key={entry.analysis_id}>
                <button disabled={busy} onClick={() => void run(async () => {
                  showReport(await getReport(token, entry.analysis_id));
                })}>
                  <strong>{entry.target_role}</strong>
                  <span>{new Date(entry.created_at).toLocaleString()}</span>
                </button>
              </li>
            ))}</ul>
          </section>
        )}
      </div>
    </div>
  );
}

function Metric({ label, value }: { label: string; value?: number | null }) {
  return (
    <article className="metric">
      <h3>{label}</h3>
      <strong>{value == null ? "—" : `${value}%`}</strong>
      {value == null ? <p>Unavailable</p> : <progress aria-label={label} max={100} value={value} />}
    </article>
  );
}
