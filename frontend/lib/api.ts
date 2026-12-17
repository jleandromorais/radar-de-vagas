// Único ponto de contato com a API FastAPI: tipos das respostas e funções de chamada.

import { ACCESS_HEADER, clearAccessKey, getAccessKey, redirectToLogin } from "@/lib/access";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

// ---------- tipos ----------

export type ResumeRead = {
  id: number;
  name: string;
  filename: string | null;
  created_at: string;
  word_count: number;
  preview: string;
};

export type Resume = {
  id: number;
  name: string;
  filename: string | null;
  text: string;
  created_at: string;
};

export type SearchSource =
  | "linkedin"
  | "gupy"
  | "vagas"
  | "catho"
  | "programathor"
  | "github"
  | "remotive"
  | "remoteok"
  | "arbeitnow"
  | "wwr";
export type JobSource = "manual" | "url" | SearchSource;

export type Job = {
  id: number;
  title: string;
  company: string | null;
  location: string | null;
  url: string | null;
  description: string;
  source: JobSource;
  posted_at: string | null;
  best_resume_id: number | null;
  best_score: number | null;
  created_at: string;
};

export type JobListItem = {
  id: number;
  title: string;
  company: string | null;
  location: string | null;
  url: string | null;
  source: JobSource;
  posted_at: string | null;
  best_resume_id: number | null;
  best_resume_name: string | null;
  best_score: number | null;
  applied: boolean;
  favorite: boolean;
  created_at: string;
};

export type ComponentKey = "skills" | "keywords" | "similarity" | "sections" | "format";
export type VerdictLevel = "excelente" | "bom" | "medio" | "baixo";
export type Priority = "alta" | "média" | "baixa";

export type Skill = { name: string; category: string };

export type Suggestion = { section: string; priority: Priority; message: string };

export type AnalysisDetails = {
  score: number;
  verdict: { level: VerdictLevel; label: string };
  components: Partial<Record<ComponentKey, number>>;
  weights: Partial<Record<ComponentKey, number>>;
  skills: { matched: Skill[]; missing: Skill[]; extra_in_resume: string[] };
  keywords: { matched: string[]; missing: string[] };
  similarity_raw: number;
  sections: Record<string, boolean>;
  format: {
    email: boolean;
    phone: boolean;
    linkedin: boolean;
    word_count: number;
    quantified_results: number;
  };
  experience: { required_years: number | null; resume_years: number | null };
  title_in_resume: boolean;
  suggestions: Suggestion[];
};

export type AIReviewEdit = {
  section: string;
  reason: string;
  example: string;
};

export type AIReview = {
  score: number;
  verdict: string;
  summary: string;
  strengths: string[];
  weaknesses: string[];
  edits: AIReviewEdit[];
  rewritten_summary: string;
  provider: string;
  model: string;
};

export type AnalysisRead = {
  id: number;
  resume_id: number;
  resume_name: string;
  score: number;
  details: AnalysisDetails;
  ai_review: AIReview | null;
};

export type JobDetail = {
  job: Job;
  analyses: AnalysisRead[];
  recommended_resume_id: number | null;
};

export type JobSearchPeriod = "24h" | "7d" | "30d";

/** todos = presencial/híbrido na cidade + remoto aberto ao Brasil. */
export type WorkMode = "todos" | "presencial" | "remoto";

export type JobSearchInput = {
  term: string;
  location: string;
  period: JobSearchPeriod;
  work_mode: WorkMode;
  limit: number;
  sources: SearchSource[];
  /** Palavras que descartam a vaga pelo título (ex.: "sênior", "java"). */
  exclude: string[];
};

export type JobSearchResult = {
  found: number;
  created: number;
  already_saved: number;
  jobs: JobListItem[];
  by_source?: Record<string, number>;
  warnings?: string[];
  /** Vagas que entraram agora (ainda não vistas). */
  new_ids: number[];
  /** Descartadas antes, repetidas entre portais ou com palavra excluída. */
  skipped: number;
};

export type SavedSearch = {
  id: number;
  name: string;
  term: string;
  location: string;
  period: JobSearchPeriod;
  work_mode: WorkMode;
  limit: number;
  sources: SearchSource[];
  exclude: string[];
  created_at: string;
  last_run_at: string | null;
};

export type SavedSearchRunAll = { searches: number; result: JobSearchResult };

export type JobManualInput = {
  title: string;
  company?: string;
  location?: string;
  url?: string;
  description: string;
};

export type ApplicationStatus =
  | "enviado"
  | "em_analise"
  | "entrevista"
  | "oferta"
  | "recusado"
  | "sem_resposta";

export type ApplicationRead = {
  id: number;
  company: string;
  role: string;
  url: string | null;
  job_id: number | null;
  resume_id: number | null;
  resume_name: string | null;
  applied_at: string;
  status: ApplicationStatus;
  channel: string;
  score: number | null;
  notes: string | null;
  updated_at: string;
};

export type ApplicationInput = {
  job_id?: number;
  resume_id?: number;
  company?: string;
  role?: string;
  url?: string;
  applied_at?: string;
  status?: ApplicationStatus;
  channel?: string;
  notes?: string;
};

export type ApplicationUpdate = Partial<
  Pick<
    ApplicationRead,
    "resume_id" | "company" | "role" | "url" | "applied_at" | "status" | "channel" | "notes"
  >
>;

export type ApplicationFilters = {
  status?: ApplicationStatus;
  resumeId?: number;
  q?: string;
};

export type CountItem = { key: string; count: number };

export type Dashboard = {
  total_resumes: number;
  total_jobs: number;
  total_applications: number;
  sent_last_7_days: number;
  average_score: number | null;
  response_rate: number;
  interview_rate: number;
  by_status: CountItem[];
  by_month: CountItem[];
  by_channel: CountItem[];
  by_resume: { resume_id: number | null; name: string; sent: number; interviews: number }[];
  top_missing_skills: { name: string; category: string; jobs: number }[];
  best_unapplied_jobs: JobListItem[];
};

export type SkillEntry = {
  id: number;
  name: string;
  category: string;
  aliases: string[];
  source: "seed" | "manual" | "discovered" | "ai";
  created_at: string;
};

export type SkillCreateInput = {
  name: string;
  category: string;
  aliases?: string[];
  source?: "manual" | "discovered" | "ai";
};

export type SkillUpdateInput = {
  name?: string;
  category?: string;
  aliases?: string[];
};

export type SkillSuggestion = {
  term: string;
  suggested_name: string;
  category: string;
  aliases: string[];
  jobs_count: number;
  sample_jobs: string[];
  source: "ats" | "ai";
};

export type ReanalyzeAllResult = {
  jobs_reanalyzed: number;
  resumes_count: number;
};

// ---------- erros ----------

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    /** Código de erro do back-end, quando houver (ex.: "access_required"). */
    readonly code?: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

type ValidationIssue = { msg?: string; loc?: (string | number)[] };

function detailToMessage(detail: unknown): string | null {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    const messages = (detail as ValidationIssue[])
      .map((issue) => {
        const field = issue.loc?.filter((part) => part !== "body").join(".");
        return field ? `${field}: ${issue.msg}` : issue.msg;
      })
      .filter(Boolean);
    return messages.length ? messages.join(" · ") : null;
  }
  return null;
}

async function readError(response: Response): Promise<ApiError> {
  let message = `Erro ${response.status} ao falar com a API.`;
  let code: string | undefined;
  try {
    const body: unknown = await response.json();
    if (body && typeof body === "object") {
      if ("detail" in body) message = detailToMessage(body.detail) ?? message;
      if ("code" in body && typeof body.code === "string") code = body.code;
    }
  } catch {
    // resposta sem JSON: fica a mensagem genérica
  }
  return new ApiError(message, response.status, code);
}

export function errorMessage(error: unknown): string {
  if (error instanceof Error) return error.message;
  return "Algo deu errado. Tente de novo.";
}

// ---------- requisição base ----------

/** fetch na API com a senha de acesso; 401 de senha leva para a tela de entrada. */
async function apiFetch(path: string, init: RequestInit = {}, accessKey = getAccessKey()): Promise<Response> {
  const headers = new Headers(init.headers);
  if (accessKey) headers.set(ACCESS_HEADER, accessKey);
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, { ...init, headers });
  } catch {
    throw new ApiError(
      `Não foi possível conectar à API em ${API_URL}. O back-end está rodando?`,
      0,
    );
  }
  if (!response.ok) {
    const error = await readError(response);
    if (error.code === "access_required") {
      clearAccessKey();
      redirectToLogin();
    }
    throw error;
  }
  return response;
}

/** Confere uma senha sem salvá-la. */
export async function checkAccessKey(key: string): Promise<boolean> {
  try {
    await apiFetch("/auth/check", {}, key);
    return true;
  } catch (error) {
    if (error instanceof ApiError && error.code === "access_required") return false;
    throw error;
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await apiFetch(path, init);
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

function sendJson<T>(method: "POST" | "PATCH", path: string, body: unknown): Promise<T> {
  return request<T>(path, {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

// ---------- currículos ----------

export const listResumes = () => request<ResumeRead[]>("/resumes");

export const getResume = (id: number) => request<Resume>(`/resumes/${id}`);

export function uploadResume(file: File, name: string): Promise<ResumeRead> {
  const form = new FormData();
  form.append("file", file);
  form.append("name", name);
  return request<ResumeRead>("/resumes", { method: "POST", body: form });
}

export const createResumeFromText = (name: string, text: string) =>
  sendJson<ResumeRead>("POST", "/resumes/text", { name, text });

export const deleteResume = (id: number) =>
  request<void>(`/resumes/${id}`, { method: "DELETE" });

// ---------- vagas ----------

export const listJobs = () => request<JobListItem[]>("/jobs");

export const getJob = (id: number) => request<JobDetail>(`/jobs/${id}`);

export const createManualJob = (input: JobManualInput) =>
  sendJson<JobDetail>("POST", "/jobs/manual", input);

export const importJobFromUrl = (url: string) =>
  sendJson<JobDetail>("POST", "/jobs/import-url", { url });

export const searchJobs = (input: JobSearchInput) =>
  sendJson<JobSearchResult>("POST", "/jobs/search", input);

export const analyzeJob = (id: number) =>
  request<JobDetail>(`/jobs/${id}/analyze`, { method: "POST" });

export const toggleFavoriteJob = (id: number) =>
  request<JobListItem>(`/jobs/${id}/favorite`, { method: "POST" });

export const reanalyzeAllJobs = () =>
  request<ReanalyzeAllResult>("/jobs/reanalyze-all", { method: "POST" });

export function requestAiReview(jobId: number, resumeId: number, force = false): Promise<AnalysisRead> {
  const params = new URLSearchParams({ resume_id: String(resumeId) });
  if (force) params.set("force", "true");
  return request<AnalysisRead>(`/jobs/${jobId}/ai-review?${params.toString()}`, { method: "POST" });
}

export async function downloadTailoredPdf(
  jobId: number,
  resumeId: number,
  customSummary?: string,
): Promise<string> {
  const params = new URLSearchParams({ resume_id: String(resumeId) });
  const trimmed = customSummary?.trim();
  const init: RequestInit = trimmed
    ? {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ custom_summary: trimmed }),
      }
    : { method: "POST" };
  const response = await apiFetch(`/jobs/${jobId}/tailored-pdf?${params.toString()}`, init);

  const disposition = response.headers.get("Content-Disposition") ?? "";
  const match = disposition.match(/filename="([^"]+)"/i);
  const filename = match?.[1] ?? "curriculo-adaptado.pdf";
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
  return filename;
}

export const deleteJob = (id: number) => request<void>(`/jobs/${id}`, { method: "DELETE" });

/** Some da lista e não volta nas próximas buscas. */
export const dismissJob = (id: number) => request<void>(`/jobs/${id}/dismiss`, { method: "POST" });

// ---------- buscas salvas ----------

export const listSavedSearches = () => request<SavedSearch[]>("/searches");

export const createSavedSearch = (input: JobSearchInput & { name?: string }) =>
  sendJson<SavedSearch>("POST", "/searches", input);

export const deleteSavedSearch = (id: number) => request<void>(`/searches/${id}`, { method: "DELETE" });

export const runSavedSearch = (id: number) =>
  request<JobSearchResult>(`/searches/${id}/run`, { method: "POST" });

export const runAllSavedSearches = () => request<SavedSearchRunAll>("/searches/run-all", { method: "POST" });

// ---------- conta do LinkedIn ----------

/** "indisponivel": a API roda sem Chrome (na nuvem); a busca usa só as páginas públicas. */
export type LinkedInConnection = "desconectado" | "conectando" | "conectado" | "indisponivel";

export type LinkedInStatus = { status: LinkedInConnection; last_error: string | null };

export const getLinkedInStatus = () => request<LinkedInStatus>("/linkedin/status");

export const connectLinkedIn = () => request<LinkedInStatus>("/linkedin/connect", { method: "POST" });

export const disconnectLinkedIn = () => request<void>("/linkedin/session", { method: "DELETE" });

// ---------- candidaturas ----------

export function listApplications(filters: ApplicationFilters = {}): Promise<ApplicationRead[]> {
  const params = new URLSearchParams();
  if (filters.status) params.set("status", filters.status);
  if (filters.resumeId !== undefined) params.set("resume_id", String(filters.resumeId));
  if (filters.q?.trim()) params.set("q", filters.q.trim());
  const query = params.toString();
  return request<ApplicationRead[]>(`/applications${query ? `?${query}` : ""}`);
}

export const createApplication = (input: ApplicationInput) =>
  sendJson<ApplicationRead>("POST", "/applications", input);

export const updateApplication = (id: number, changes: ApplicationUpdate) =>
  sendJson<ApplicationRead>("PATCH", `/applications/${id}`, changes);

export const deleteApplication = (id: number) =>
  request<void>(`/applications/${id}`, { method: "DELETE" });

// ---------- painel ----------

export const getDashboard = () => request<Dashboard>("/dashboard");

// ---------- catálogo de habilidades ----------

export const listSkills = () => request<SkillEntry[]>("/skills");

export const listSkillCategories = () => request<string[]>("/skills/categories");

export const createSkill = (input: SkillCreateInput) =>
  sendJson<SkillEntry>("POST", "/skills", input);

export const updateSkill = (id: number, input: SkillUpdateInput) =>
  sendJson<SkillEntry>("PATCH", `/skills/${id}`, input);

export const deleteSkill = (id: number) =>
  request<void>(`/skills/${id}`, { method: "DELETE" });

export function getSkillSuggestions(jobId?: number, limit = 20): Promise<SkillSuggestion[]> {
  const params = new URLSearchParams({ limit: String(limit) });
  if (jobId !== undefined) params.set("job_id", String(jobId));
  return request<SkillSuggestion[]>(`/skills/suggestions?${params.toString()}`);
}

export function discoverSkillsWithAi(jobId?: number, limit = 12): Promise<SkillSuggestion[]> {
  const params = new URLSearchParams({ limit: String(limit) });
  if (jobId !== undefined) params.set("job_id", String(jobId));
  return request<SkillSuggestion[]>(`/skills/discover-ai?${params.toString()}`, { method: "POST" });
}

export const dismissSkillTerm = (term: string) =>
  sendJson<void>("POST", "/skills/dismiss", { term });
