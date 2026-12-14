"""Schemas do painel (dashboard)."""
from sqlmodel import SQLModel

from app.schemas.job import JobListItem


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
