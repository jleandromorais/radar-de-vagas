"""Tabelas do banco SQLite (SQLModel)."""
from datetime import date, datetime
from typing import Any

from sqlmodel import JSON, Column, Field, SQLModel

from app.domain.application_status import utcnow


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
    source: str = "manual"
    posted_at: str | None = None
    best_resume_id: int | None = None
    best_score: float | None = None
    favorite: bool = Field(default=False)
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
    source: str = "seed"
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
