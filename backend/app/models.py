from datetime import UTC, date, datetime
from typing import Any, Literal

from sqlmodel import JSON, Column, Field, SQLModel


def utcnow() -> datetime:
    return datetime.now(UTC)


ApplicationStatus = Literal["enviado", "em_analise", "entrevista", "oferta", "recusado", "sem_resposta"]
APPLICATION_STATUSES: tuple[str, ...] = ApplicationStatus.__args__
SearchSource = Literal["linkedin", "gupy", "vagas", "catho", "programathor", "remotive", "remoteok"]
WorkMode = Literal["todos", "presencial", "remoto"]  # todos = presencial/híbrido + remoto


# ---------- Tabelas ----------

class Resume(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str
    filename: str | None = None
    text: str
    created_at: datetime = Field(default_factory=utcnow)


class Job(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    title: str
    company: str | None = None
    location: str | None = None
    url: str | None = Field(default=None, index=True)
    description: str
    source: str = "manual"  # manual | url | linkedin
    posted_at: str | None = None
    best_resume_id: int | None = None
    best_score: float | None = None
    created_at: datetime = Field(default_factory=utcnow)


class Analysis(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    job_id: int = Field(foreign_key="job.id", index=True)
    resume_id: int = Field(foreign_key="resume.id", index=True)
    score: float
    details: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    ai_review: dict[str, Any] | None = Field(default=None, sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=utcnow)


class Application(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    company: str
    role: str
    url: str | None = None
    job_id: int | None = Field(default=None, foreign_key="job.id")
    resume_id: int | None = Field(default=None, foreign_key="resume.id")
    applied_at: date = Field(default_factory=date.today)
    status: str = "enviado"
    channel: str = "LinkedIn"
    score: float | None = None
    notes: str | None = None
    updated_at: datetime = Field(default_factory=utcnow)


class SkillEntry(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(unique=True, index=True)
    category: str = "Outros"
    aliases: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    source: str = "seed"  # seed | manual | discovered | ai
    created_at: datetime = Field(default_factory=utcnow)


class DismissedTerm(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    term: str = Field(unique=True, index=True)
    created_at: datetime = Field(default_factory=utcnow)


class DismissedJob(SQLModel, table=True):
    """Vaga descartada: não volta nas próximas buscas (pelo link ou por cargo + empresa)."""

    id: int | None = Field(default=None, primary_key=True)
    url: str | None = Field(default=None, index=True)
    key: str = Field(index=True)
    title: str
    company: str | None = None
    created_at: datetime = Field(default_factory=utcnow)


class SavedSearch(SQLModel, table=True):
    """Busca que o usuário repete sempre ("python jr · Recife · 7 dias")."""

    id: int | None = Field(default=None, primary_key=True)
    name: str
    term: str
    location: str = ""
    period: str = "7d"
    work_mode: str = "todos"
    limit: int = 10
    sources: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    exclude: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=utcnow)
    last_run_at: datetime | None = None


# ---------- Schemas de entrada e saída ----------

class ResumeText(SQLModel):
    name: str
    text: str


class ResumeRead(SQLModel):
    id: int
    name: str
    filename: str | None
    created_at: datetime
    word_count: int
    preview: str


class JobManual(SQLModel):
    title: str
    company: str | None = None
    location: str | None = None
    url: str | None = None
    description: str


class JobSearch(SQLModel):
    term: str = Field(min_length=2)
    location: str = ""
    period: Literal["24h", "7d", "30d"] = "7d"
    work_mode: WorkMode = "todos"
    remote: bool = False  # legado: equivale a work_mode="remoto"
    limit: int = Field(default=15, ge=1, le=100)
    sources: list[SearchSource] = Field(default_factory=lambda: ["linkedin"], min_length=1)
    exclude: list[str] = Field(default_factory=list)  # palavras que descartam a vaga pelo título

    @property
    def mode(self) -> WorkMode:
        return "remoto" if self.remote else self.work_mode


class JobImportUrl(SQLModel):
    url: str


class TailoredPdfInput(SQLModel):
    custom_summary: str | None = None


class JobListItem(SQLModel):
    id: int
    title: str
    company: str | None
    location: str | None
    url: str | None
    source: str
    posted_at: str | None
    best_resume_id: int | None
    best_resume_name: str | None
    best_score: float | None
    applied: bool
    created_at: datetime


class AnalysisRead(SQLModel):
    id: int
    resume_id: int
    resume_name: str
    score: float
    details: dict[str, Any]
    ai_review: dict[str, Any] | None


class JobDetail(SQLModel):
    job: Job
    analyses: list[AnalysisRead]
    recommended_resume_id: int | None


class JobSearchResult(SQLModel):
    found: int
    created: int
    already_saved: int
    jobs: list[JobListItem]
    by_source: dict[str, int] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    new_ids: list[int] = Field(default_factory=list)  # vagas que entraram agora (ainda não vistas)
    skipped: int = 0  # descartadas antes, repetidas entre portais ou com palavra excluída


class SavedSearchCreate(JobSearch):
    name: str | None = None


class SavedSearchRead(SQLModel):
    id: int
    name: str
    term: str
    location: str
    period: str
    work_mode: str
    limit: int
    sources: list[str]
    exclude: list[str]
    created_at: datetime
    last_run_at: datetime | None


class SavedSearchRunAll(SQLModel):
    searches: int
    result: JobSearchResult


class ApplicationCreate(SQLModel):
    """Com job_id, empresa/cargo/link/nota vêm da vaga; sem job_id, company e role são obrigatórios."""

    job_id: int | None = None
    resume_id: int | None = None
    company: str | None = None
    role: str | None = None
    url: str | None = None
    applied_at: date | None = None
    status: ApplicationStatus = "enviado"
    channel: str = "LinkedIn"
    notes: str | None = None


class ApplicationUpdate(SQLModel):
    resume_id: int | None = None
    company: str | None = None
    role: str | None = None
    url: str | None = None
    applied_at: date | None = None
    status: ApplicationStatus | None = None
    channel: str | None = None
    notes: str | None = None


class ApplicationRead(SQLModel):
    id: int
    company: str
    role: str
    url: str | None
    job_id: int | None
    resume_id: int | None
    resume_name: str | None
    applied_at: date
    status: str
    channel: str
    score: float | None
    notes: str | None
    updated_at: datetime


# ---------- Dashboard ----------

class CountItem(SQLModel):
    key: str
    count: int


class ResumeUsage(SQLModel):
    resume_id: int | None
    name: str
    sent: int
    interviews: int


class MissingSkill(SQLModel):
    name: str
    category: str
    jobs: int


class DashboardData(SQLModel):
    total_resumes: int
    total_jobs: int
    total_applications: int
    sent_last_7_days: int
    average_score: float | None
    response_rate: float
    interview_rate: float
    by_status: list[CountItem]
    by_month: list[CountItem]
    by_channel: list[CountItem]
    by_resume: list[ResumeUsage]
    top_missing_skills: list[MissingSkill]
    best_unapplied_jobs: list[JobListItem]


# ---------- Catálogo dinâmico de habilidades ----------

class SkillCreate(SQLModel):
    name: str = Field(min_length=1, max_length=80)
    category: str = "Outros"
    aliases: list[str] = Field(default_factory=list)
    source: Literal["manual", "discovered", "ai"] = "manual"


class SkillUpdate(SQLModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    category: str | None = None
    aliases: list[str] | None = None


class SkillRead(SQLModel):
    id: int
    name: str
    category: str
    aliases: list[str]
    source: str
    created_at: datetime


class SkillSuggestion(SQLModel):
    term: str
    suggested_name: str
    category: str
    aliases: list[str]
    jobs_count: int
    sample_jobs: list[str]
    source: Literal["ats", "ai"] = "ats"


class DismissTermInput(SQLModel):
    term: str = Field(min_length=1, max_length=100)


class ReanalyzeAllResult(SQLModel):
    jobs_reanalyzed: int
    resumes_count: int
