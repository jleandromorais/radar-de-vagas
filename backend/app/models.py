from datetime import UTC, date, datetime
from typing import Any, Literal

from sqlmodel import JSON, Column, Field, SQLModel


def utcnow() -> datetime:
    return datetime.now(UTC)


ApplicationStatus = Literal["enviado", "em_analise", "entrevista", "oferta", "recusado", "sem_resposta"]
APPLICATION_STATUSES: tuple[str, ...] = ApplicationStatus.__args__
SearchSource = Literal["linkedin", "vagas", "catho", "programathor", "remotive", "remoteok"]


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
    remote: bool = False
    limit: int = Field(default=15, ge=1, le=100)
    sources: list[SearchSource] = Field(default_factory=lambda: ["linkedin"], min_length=1)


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
