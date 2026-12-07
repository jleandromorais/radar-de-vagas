from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from app.database import get_session
from app.models import (
    Analysis,
    AnalysisRead,
    Application,
    Job,
    JobDetail,
    JobImportUrl,
    JobListItem,
    JobManual,
    JobSearch,
    JobSearchResult,
)
from app.services.linkedin import (
    LinkedInBlocked,
    LinkedInClient,
    LinkedInError,
    LinkedInJob,
    canonical_url,
    job_id_from_url,
)
from app.services.linkedin_browser import LinkedInBrowserClient, LinkedInLoginRequired, session
from app.services.matching import analyze_job, delete_analyses
from app.services.queries import applied_job_ids, job_list_item, resume_names

router = APIRouter(prefix="/jobs", tags=["Vagas"])

MIN_DESCRIPTION = 50


def get_linkedin_client() -> LinkedInClient | LinkedInBrowserClient:
    """Com a conta conectada, busca logado no Chrome; senão, usa as páginas públicas."""
    return LinkedInBrowserClient() if session.status == "conectado" else LinkedInClient()


# ---------- auxiliares ----------

def _get_job_or_404(session: Session, job_id: int) -> Job:
    job = session.get(Job, job_id)
    if not job:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Vaga não encontrada.")
    return job


def _detail(session: Session, job: Job) -> JobDetail:
    names = resume_names(session)
    analyses = session.exec(
        select(Analysis).where(Analysis.job_id == job.id).order_by(Analysis.score.desc())
    ).all()
    return JobDetail(
        job=job,
        analyses=[
            AnalysisRead(
                id=a.id, resume_id=a.resume_id, resume_name=names.get(a.resume_id, "?"),
                score=a.score, details=a.details, ai_review=a.ai_review,
            )
            for a in analyses
        ],
        recommended_resume_id=job.best_resume_id,
    )


def _find_by_url(session: Session, url: str) -> Job | None:
    return session.exec(select(Job).where(Job.url == url)).first()


def _save_and_analyze(session: Session, job: Job) -> Job:
    session.add(job)
    session.commit()
    session.refresh(job)
    analyze_job(session, job)
    return job


def _from_linkedin(item: LinkedInJob, source: str) -> Job:
    return Job(
        title=item.title, company=item.company, location=item.location, url=item.url,
        description=item.description, posted_at=item.posted_at, source=source,
    )


def _linkedin_http_error(exc: LinkedInError) -> HTTPException:
    if isinstance(exc, LinkedInLoginRequired):
        code = status.HTTP_401_UNAUTHORIZED
    elif isinstance(exc, LinkedInBlocked):
        code = status.HTTP_429_TOO_MANY_REQUESTS
    else:
        code = status.HTTP_502_BAD_GATEWAY
    return HTTPException(code, str(exc))


# ---------- rotas ----------

@router.post("/manual", response_model=JobDetail, status_code=status.HTTP_201_CREATED)
def create_manual_job(body: JobManual, session: Session = Depends(get_session)):
    if len(body.description.strip()) < MIN_DESCRIPTION:
        raise HTTPException(422, "Cole a descrição completa da vaga (mínimo 50 caracteres).")
    job = _save_and_analyze(session, Job(**body.model_dump(), source="manual"))
    return _detail(session, job)


@router.post("/import-url", response_model=JobDetail)
def import_job_from_url(
    body: JobImportUrl,
    session: Session = Depends(get_session),
    linkedin: LinkedInClient = Depends(get_linkedin_client),
):
    """Importa uma vaga pelo link do LinkedIn. Se ela já estiver salva, devolve a existente."""
    try:
        url = canonical_url(job_id_from_url(body.url))
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

    if existing := _find_by_url(session, url):
        return _detail(session, existing)

    try:
        item = linkedin.fetch_job(url)
    except LinkedInError as exc:
        raise _linkedin_http_error(exc) from exc
    return _detail(session, _save_and_analyze(session, _from_linkedin(item, source="url")))


@router.post("/search", response_model=JobSearchResult)
def search_linkedin(
    body: JobSearch,
    session: Session = Depends(get_session),
    linkedin: LinkedInClient = Depends(get_linkedin_client),
):
    """Busca vagas no LinkedIn, salva as novas e analisa cada uma contra todos os currículos."""
    try:
        found = linkedin.search(body.term, body.location, body.period, body.remote, body.limit)
    except LinkedInError as exc:
        raise _linkedin_http_error(exc) from exc

    jobs: list[Job] = []
    created = 0
    for item in found:
        if len(item.description) < MIN_DESCRIPTION:
            continue
        job = _find_by_url(session, item.url)
        if job is None:
            job = _save_and_analyze(session, _from_linkedin(item, source="linkedin"))
            created += 1
        jobs.append(job)

    jobs.sort(key=lambda j: -(j.best_score or 0))
    names, applied = resume_names(session), applied_job_ids(session)
    return JobSearchResult(
        found=len(found),
        created=created,
        already_saved=len(jobs) - created,
        jobs=[job_list_item(j, names, applied) for j in jobs],
    )


@router.get("", response_model=list[JobListItem])
def list_jobs(session: Session = Depends(get_session)):
    names, applied = resume_names(session), applied_job_ids(session)
    jobs = session.exec(select(Job).order_by(Job.created_at.desc())).all()
    return [job_list_item(j, names, applied) for j in jobs]


@router.get("/{job_id}", response_model=JobDetail)
def get_job(job_id: int, session: Session = Depends(get_session)):
    return _detail(session, _get_job_or_404(session, job_id))


@router.post("/{job_id}/analyze", response_model=JobDetail)
def reanalyze_job(job_id: int, session: Session = Depends(get_session)):
    job = _get_job_or_404(session, job_id)
    analyze_job(session, job)
    return _detail(session, job)


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_job(job_id: int, session: Session = Depends(get_session)):
    job = _get_job_or_404(session, job_id)
    delete_analyses(session, job_id=job_id)
    for application in session.exec(select(Application).where(Application.job_id == job_id)):
        application.job_id = None  # a candidatura continua registrada
        session.add(application)
    session.delete(job)
    session.commit()
