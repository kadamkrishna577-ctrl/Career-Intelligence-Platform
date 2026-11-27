import type { Report } from "./api";

export default function ScoreBreakdown({ report }: { report: Report }) {
  const matched = report.matched_skills.length;
  const missing = report.missing_skills.length;
  const total = matched + missing;
  const keyword = report.coverage_percent * 0.6;
  const hasCombined = report.ats_score != null && report.semantic_score != null;
  const semantic = (report.semantic_score ?? 0) * 0.4;
  if (!total && !hasCombined) return null;

  return (
    <section className="surface score-breakdown" aria-label="Score breakdown">
      {total > 0 && (
        <figure>
          <figcaption>Reviewed skills</figcaption>
          <div className="bar-track" aria-hidden="true">
            <span className="bar-strong" style={{ width: `${100 * matched / total}%` }} />
            <span className="bar-missing" style={{ width: `${100 * missing / total}%` }} />
          </div>
          <div className="bar-legend"><span><i className="bar-strong" />{matched} matched</span>
            <span><i className="bar-missing" />{missing} not found</span></div>
        </figure>
      )}
      {hasCombined && (
        <figure>
          <figcaption>Points earned toward 100</figcaption>
          <div className="bar-track" aria-hidden="true">
            <span className="bar-strong" style={{ width: `${keyword}%` }} />
            <span className="bar-semantic" style={{ width: `${semantic}%` }} />
          </div>
          <div className="bar-legend"><span><i className="bar-strong" />Keywords {keyword.toFixed(1)} / 60</span>
            <span><i className="bar-semantic" />Similarity {semantic.toFixed(1)} / 40</span></div>
        </figure>
      )}
    </section>
  );
}
