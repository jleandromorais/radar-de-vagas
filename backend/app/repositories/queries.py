"""Consultas reutilizáveis ao banco (camada de repositórios)."""
from sqlmodel import Session, select

from app.models import Analysis, Application, Job, Resume
from app.schemas import JobListItem


def resume_names(session: Session) -> dict[int, str]:
    return {r.id: r.name for r in session.exec(select(Resume)) if r.id is not None}


def applied_job_ids(session: Session) -> set[int]:
    return {job_id for job_id in session.exec(select(Application.job_id)) if job_id}


def job_list_item(job: Job, names: dict[int, str], applied: set[int]) -> JobListItem:
    return JobListItem(
        **job.model_dump(include=set(JobListItem.model_fields) & set(Job.model_fields)),
        best_resume_name=names.get(job.best_resume_id),
        applied=job.id in applied,
    )


def analysis_for(session: Session, job_id: int, resume_id: int) -> Analysis | None:
    return session.exec(
        select(Analysis).where(Analysis.job_id == job_id, Analysis.resume_id == resume_id)
    ).first()
