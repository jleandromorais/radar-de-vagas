"""Schemas de entrada e saída para candidaturas."""
from datetime import date, datetime

from sqlmodel import SQLModel

from app.domain.application_status import ApplicationStatus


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
