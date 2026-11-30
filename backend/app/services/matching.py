"""Liga o motor ATS ao banco: analisa vagas x currículos e grava o resultado."""
from sqlmodel import Session, delete, select

from app.models import Analysis, Job, Resume
from app.services.ats import analyze


def analyze_job(session: Session, job: Job, resumes: list[Resume] | None = None) -> list[Analysis]:
    """Refaz a análise da vaga contra todos os currículos e atualiza o melhor currículo da vaga."""
    if resumes is None:
        resumes = list(session.exec(select(Resume)))
    old = {a.resume_id: a for a in session.exec(select(Analysis).where(Analysis.job_id == job.id))}

    analyses = []
    for resume in resumes:
        details = analyze(job.description, resume.text, job.title)
        analysis = old.get(resume.id) or Analysis(job_id=job.id, resume_id=resume.id, score=0)
        analysis.score = details["score"]
        analysis.details = details
        session.add(analysis)
        analyses.append(analysis)

    best = max(analyses, key=lambda a: a.score, default=None)
    job.best_resume_id = best.resume_id if best else None
    job.best_score = best.score if best else None
    session.add(job)
    session.commit()
    for a in analyses:
        session.refresh(a)
    return analyses


def analyze_resume_against_all_jobs(session: Session, resume: Resume) -> None:
    """Quando entra um currículo novo, todas as vagas salvas ganham a análise dele."""
    for job in session.exec(select(Job)).all():
        analysis = Analysis(job_id=job.id, resume_id=resume.id, score=0)
        details = analyze(job.description, resume.text, job.title)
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
