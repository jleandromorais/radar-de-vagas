"""Schemas de buscas salvas."""
from datetime import datetime

from sqlmodel import SQLModel

from app.schemas.job import JobSearch, JobSearchResult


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
