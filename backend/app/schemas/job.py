"""Schemas de entrada e saída para vagas e análises."""
from datetime import datetime
from typing import Any, Literal

from sqlmodel import Field, SQLModel

from app.domain.application_status import SearchSource, WorkMode
from app.models import Job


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
    exclude: list[str] = Field(default_factory=list)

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
    favorite: bool = False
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
    new_ids: list[int] = Field(default_factory=list)
    skipped: int = 0


class ReanalyzeAllResult(SQLModel):
    jobs_reanalyzed: int
    resumes_count: int
