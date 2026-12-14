"""Casos de uso de currículos (independente de HTTP/FastAPI)."""
from __future__ import annotations

from sqlmodel import Session, select

from app.core.config import settings
from app.core.errors import InvalidInputError, NotFoundError, PayloadTooLargeError
from app.integrations.documents import clean_text, extract_text
from app.models import Application, Job, Resume
from app.schemas import ResumeRead, ResumeText
from app.services.matching import analyze_resume_against_all_jobs, delete_analyses, recompute_best


def _to_read(resume: Resume) -> ResumeRead:
    return ResumeRead(
        id=resume.id,
        name=resume.name,
        filename=resume.filename,
        created_at=resume.created_at,
        word_count=len(resume.text.split()),
        preview=resume.text[:300],
    )


def _save(session: Session, resume: Resume) -> ResumeRead:
    session.add(resume)
    session.commit()
    session.refresh(resume)
    analyze_resume_against_all_jobs(session, resume)
    return _to_read(resume)


def create_from_file(session: Session, *, filename: str, data: bytes, name: str = "") -> ResumeRead:
    if len(data) > settings.max_file_bytes:
        raise PayloadTooLargeError("Arquivo maior que 5 MB.")
    try:
        text = extract_text(filename, data)
    except ValueError as exc:
        raise InvalidInputError(str(exc)) from exc
    resume = Resume(name=name.strip() or (filename or "Currículo"), filename=filename or None, text=text)
    return _save(session, resume)


def create_from_text(session: Session, body: ResumeText) -> ResumeRead:
    text = clean_text(body.text)
    if len(text) < settings.min_text_length:
        raise InvalidInputError("Texto muito curto para ser um currículo.")
    return _save(session, Resume(name=body.name.strip() or "Currículo", text=text))


def list_resumes(session: Session) -> list[ResumeRead]:
    return [_to_read(r) for r in session.exec(select(Resume).order_by(Resume.created_at.desc()))]


def get_resume(session: Session, resume_id: int) -> Resume:
    resume = session.get(Resume, resume_id)
    if not resume:
        raise NotFoundError("Currículo não encontrado.")
    return resume


def delete_resume(session: Session, resume_id: int) -> None:
    resume = get_resume(session, resume_id)
    delete_analyses(session, resume_id=resume_id)
    for application in session.exec(select(Application).where(Application.resume_id == resume_id)):
        application.resume_id = None  # mantém o histórico de candidaturas
        session.add(application)
    session.delete(resume)
    session.flush()
    for job in session.exec(select(Job).where(Job.best_resume_id == resume_id)):
        recompute_best(session, job)
    session.commit()
