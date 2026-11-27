export type Report = {
  analysis_id: string;
  target_role: string;
  matched_skills: string[];
  missing_skills: string[];
  coverage_percent: number;
  recommendations: string[];
  match_evidence?: Record<string, string>;
  ats_score?: number | null;
  semantic_score?: number | null;
  semantic_note?: string | null;
  related_skills?: { wording: string; keywords: string[]; evidence: Record<string, string> }[];
  related_skills_note?: string | null;
  ats_reasons?: { title: string; detail: string; next_step: string }[];
};

export type HistoryEntry = {
  analysis_id: string;
  target_role: string;
  created_at: string;
};

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export async function request<T>(
  path: string,
  options: RequestInit = {},
  token?: string,
): Promise<T> {
  const headers = new Headers(options.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const response = await fetch(path, { ...options, headers });

  if (!response.ok) {
    const body = await response.json().catch(() => null);
    const detail = body?.detail;

    let message = `Request failed (${response.status}).`;
    if (typeof detail === "string") {
      message = detail;
    } else if (Array.isArray(detail)) {
      message = detail.map((item) => item.msg).join(" ");
    }
    throw new ApiError(response.status, message);
  }

  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export function register(username: string, password: string) {
  return request<{ username: string }>("/auth/register", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
}

export function login(username: string, password: string) {
  return request<{ access_token: string }>("/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
}

export function logout(token: string) {
  return request<void>("/auth/logout", { method: "POST" }, token);
}

export function getHistory(token: string, signal?: AbortSignal) {
  return request<HistoryEntry[]>("/analyses/history", { signal }, token);
}

export function getReport(token: string, id: string, signal?: AbortSignal) {
  return request<Report>(
    `/analyses/skill-match/${encodeURIComponent(id)}`,
    { signal },
    token,
  );
}

export async function createReport(token: string, form: FormData) {
  const report = await request<Report>(
    "/analyses/skill-match",
    { method: "POST", body: form },
    token,
  );

  if (!report.analysis_id) {
    throw new Error("The API response is missing the saved analysis ID.");
  }
  return report;
}
