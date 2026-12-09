"""Liga o motor ATS ao banco: analisa vagas x currículos e grava o resultado."""
from sqlmodel import Session, delete, select

from app.models import Analysis, Job, Resume
from app.services.ats import analyze
from app.services.skill_catalog import load_skill_catalog


def _analyze_job_with_catalog(
    session: Session,
    job: Job,
    resumes: list[Resume],
    skill_aliases: dict[str, list[str]],
    skill_category: dict[str, str],
) -> list[Analysis]:
    old = {a.resume_id: a for a in session.exec(select(Analysis).where(Analysis.job_id == job.id))}

    analyses = []
    for resume in resumes:
        details = analyze(
            job.description,
            resume.text,
            job.title,
            skill_aliases=skill_aliases,
            skill_category=skill_category,
        )
        analysis = old.get(resume.id) or Analysis(job_id=job.id, resume_id=resume.id, score=0)
        analysis.score = details["score"]
        analysis.details = details
        session.add(analysis)
        analyses.append(analysis)

    best = max(analyses, key=lambda a: a.score, default=None)
    job.best_resume_id = best.resume_id if best else None
    job.best_score = best.score if best else None
    session.add(job)
    return analyses


def analyze_job(session: Session, job: Job, resumes: list[Resume] | None = None) -> list[Analysis]:
    """Refaz a análise da vaga contra todos os currículos e atualiza o melhor currículo da vaga."""
    if resumes is None:
        resumes = list(session.exec(select(Resume)))
    skill_aliases, skill_category = load_skill_catalog(session)
    analyses = _analyze_job_with_catalog(session, job, resumes, skill_aliases, skill_category)
    session.commit()
    for a in analyses:
        session.refresh(a)
    return analyses


def reanalyze_all_jobs(session: Session) -> tuple[int, int]:
    """Recalcula todas as vagas salvas contra todos os currículos usando o catálogo atual de skills."""
    resumes = list(session.exec(select(Resume)))
    jobs = list(session.exec(select(Job)))
    skill_aliases, skill_category = load_skill_catalog(session)
    for job in jobs:
        _analyze_job_with_catalog(session, job, resumes, skill_aliases, skill_category)
    session.commit()
    return len(jobs), len(resumes)


def analyze_resume_against_all_jobs(session: Session, resume: Resume) -> None:
    """Quando entra um currículo novo, todas as vagas salvas ganham a análise dele."""
    skill_aliases, skill_category = load_skill_catalog(session)
    for job in session.exec(select(Job)).all():
        analysis = Analysis(job_id=job.id, resume_id=resume.id, score=0)
        details = analyze(
            job.description,
            resume.text,
            job.title,
            skill_aliases=skill_aliases,
            skill_category=skill_category,
        )
        analysis.score = details["score"]
        analysis.details = details
        session.add(analysis)
        if job.best_score is None or analysis.score > job.best_score:
            job.best_score = analysis.score
            job.best_resume_id = resume.id
            session.add(job)
    session.commit()


def recompute_best(session: Session, job: Job) -> None:
    scores = session.exec(select(Analysis).where(Analysis.job_id == job.id)).all()
    best = max(scores, key=lambda a: a.score, default=None)
    job.best_resume_id = best.resume_id if best else None
    job.best_score = best.score if best else None
    session.add(job)


def delete_analyses(session: Session, *, job_id: int | None = None, resume_id: int | None = None) -> None:
    stmt = delete(Analysis)
    if job_id is not None:
        stmt = stmt.where(Analysis.job_id == job_id)
    if resume_id is not None:
        stmt = stmt.where(Analysis.resume_id == resume_id)
    session.exec(stmt)
