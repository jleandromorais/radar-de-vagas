import math
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, Response, status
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
    ReanalyzeAllResult,
    Resume,
    TailoredPdfInput,
)
from app.services.ai_review import AIReviewer, AIReviewError, AIReviewNotConfigured, AIReviewRateLimit, get_ai_reviewer
from app.services.job_sources import (
    SOURCE_DISPLAY_NAMES,
    ExternalJob,
    JobSourceError,
    MultiSourceJobClient,
    parse_city_uf,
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
from app.services.matching import analyze_job, delete_analyses, reanalyze_all_jobs
from app.services.queries import applied_job_ids, job_list_item, resume_names
from app.services.resume_pdf import render_resume_pdf, safe_pdf_filename
from app.services.resume_tailor import ResumeTailor, get_resume_tailor
from app.services.triage import Triage, dismiss

router = APIRouter(prefix="/jobs", tags=["Vagas"])

MIN_DESCRIPTION = 50


SUPPORTED_IMPORT_HOSTS = (
    "vagas.com.br",
    "catho.com.br",
    "programathor.com.br",
    "remotive.com",
    "remoteok.com",
    "gupy.io",
    "geekhunter.com.br",
    "infojobs.com.br",
)


def get_linkedin_client() -> LinkedInClient | LinkedInBrowserClient:
    """Com a conta conectada, busca logado no Chrome; senão, usa as páginas públicas."""
    return LinkedInBrowserClient() if session.status == "conectado" else LinkedInClient()


def get_multi_source_client() -> MultiSourceJobClient:
    """Cliente de busca para portais abertos além do LinkedIn (injetável nos testes)."""
    return MultiSourceJobClient()


def get_reviewer() -> AIReviewer:
    """Provedor de revisão com IA (trocável via AI_PROVIDER / injetável nos testes)."""
    try:
        return get_ai_reviewer()
    except AIReviewNotConfigured as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc


def get_tailor() -> ResumeTailor:
    """Adaptador de currículo com IA (trocável via AI_PROVIDER / injetável nos testes)."""
    try:
        return get_resume_tailor()
    except AIReviewNotConfigured as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc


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


def _remove_job(session: Session, job: Job) -> None:
    job_id = job.id
    delete_analyses(session, job_id=job_id)
    for application in session.exec(select(Application).where(Application.job_id == job_id)):
        application.job_id = None  # a candidatura continua registrada
        session.add(application)
    session.delete(job)
    session.commit()


def _from_linkedin(item: LinkedInJob, source: str) -> Job:
    return Job(
        title=item.title, company=item.company, location=item.location, url=item.url,
        description=item.description, posted_at=item.posted_at, source=source,
    )


def _external_from_linkedin(item: LinkedInJob) -> ExternalJob:
    return ExternalJob(
        title=item.title,
        company=item.company,
        location=item.location,
        url=item.url,
        description=item.description,
        posted_at=item.posted_at,
        source="linkedin",
    )


def _from_external(item: ExternalJob, source: str | None = None) -> Job:
    return Job(
        title=item.title,
        company=item.company,
        location=item.location,
        url=item.url,
        description=item.description,
        posted_at=item.posted_at,
        source=source or item.source,
    )


def _is_supported_external_url(url: str) -> bool:
    host = urlparse(url.strip()).netloc.lower()
    return any(domain in host for domain in SUPPORTED_IMPORT_HOSTS)


# Respondem por API: uma chamada traz muitas vagas, então cada uma busca a quantidade inteira.
API_SOURCES = {"gupy", "remotive", "remoteok"}
LINKEDIN_QUOTA = 15  # maior fonte para cidades como Recife; lê vaga por vaga, com pausas


def _quota(source: str, sources: list[str], limit: int) -> int:
    """Quantas vagas pedir a cada portal. Os que abrem vaga por vaga dividem a cota, para não ficar lento."""
    if len(sources) == 1 or source in API_SOURCES:
        return limit
    if source == "linkedin":
        return min(limit, LINKEDIN_QUOTA)
    return min(limit, max(3, math.ceil(limit / len(sources)) + 2))


def _search_linkedin(
    linkedin: LinkedInClient | LinkedInBrowserClient, body: JobSearch, quota: int
) -> list[ExternalJob]:
    """Em "Remoto + presencial" com cidade, busca na cidade e depois vagas remotas do Brasil inteiro."""
    city_slug, _ = parse_city_uf(body.location)
    if body.mode != "todos" or not city_slug:
        items = linkedin.search(body.term, body.location, body.period, body.mode, quota)
        return [_external_from_linkedin(item) for item in items]
    local = linkedin.search(body.term, body.location, body.period, "todos", math.ceil(quota / 2))
    remaining = quota - len(local)
    remote = linkedin.search(body.term, "Brasil", body.period, "remoto", remaining) if remaining > 0 else []
    unique = {item.url: item for item in [*local, *remote]}
    return [_external_from_linkedin(item) for item in unique.values()]


def _interleave(groups: list[list[ExternalJob]], limit: int) -> list[ExternalJob]:
    """Intercala vagas de vários portais para trazer variedade dentro do limite pedido."""
    mixed: list[ExternalJob] = []
    index = 0
    while len(mixed) < limit:
        added = False
        for group in groups:
            if index < len(group):
                mixed.append(group[index])
                added = True
                if len(mixed) >= limit:
                    break
        if not added:
            break
        index += 1
    return mixed


def _linkedin_http_error(exc: LinkedInError) -> HTTPException:
    if isinstance(exc, LinkedInLoginRequired):
        code = status.HTTP_401_UNAUTHORIZED
    elif isinstance(exc, LinkedInBlocked):
        code = status.HTTP_429_TOO_MANY_REQUESTS
    else:
        code = status.HTTP_502_BAD_GATEWAY
    return HTTPException(code, str(exc))


def _ai_http_error(exc: AIReviewError) -> HTTPException:
    if isinstance(exc, AIReviewNotConfigured):
        code = status.HTTP_503_SERVICE_UNAVAILABLE
    elif isinstance(exc, AIReviewRateLimit):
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
    multi_client: MultiSourceJobClient = Depends(get_multi_source_client),
):
    """Importa uma vaga pelo link (LinkedIn, Vagas.com, Catho, ProgramaThor, Gupy...)."""
    raw_url = body.url.strip()
    if "linkedin.com" in urlparse(raw_url).netloc.lower():
        try:
            url = canonical_url(job_id_from_url(raw_url))
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        if existing := _find_by_url(session, url):
            return _detail(session, existing)
        try:
            item = linkedin.fetch_job(url)
        except LinkedInError as exc:
            raise _linkedin_http_error(exc) from exc
        return _detail(session, _save_and_analyze(session, _from_linkedin(item, source="url")))

    if not _is_supported_external_url(raw_url):
        raise HTTPException(
            422,
            "Link não reconhecido. Use um link de vaga do LinkedIn, Vagas.com, Catho, ProgramaThor, Gupy "
            "ou cole a descrição manualmente.",
        )
    if existing := _find_by_url(session, raw_url):
        return _detail(session, existing)
    try:
        external = multi_client.fetch_url(raw_url)
    except JobSourceError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from exc
    return _detail(session, _save_and_analyze(session, _from_external(external)))


def run_search(
    body: JobSearch,
    session: Session,
    linkedin: LinkedInClient | LinkedInBrowserClient,
    multi_client: MultiSourceJobClient,
) -> JobSearchResult:
    """Busca nos portais, tira as vagas descartadas/repetidas/excluídas, salva as novas e analisa cada uma."""
    sources = list(dict.fromkeys(body.sources))
    triage = Triage(session, body.exclude)

    groups: list[list[ExternalJob]] = []
    by_source: dict[str, int] = {source: 0 for source in sources}
    warnings: list[str] = []
    single_linkedin_error: LinkedInError | None = None

    for source in sources:
        quota = _quota(source, sources, body.limit)
        try:
            if source == "linkedin":
                ext = _search_linkedin(linkedin, body, quota)
            else:
                ext = multi_client.search_source(
                    source,
                    term=body.term,
                    location=body.location,
                    period=body.period,
                    work_mode=body.mode,
                    limit=quota,
                )
        except LinkedInError as exc:
            if len(sources) == 1:
                single_linkedin_error = exc
            else:
                warnings.append(f"LinkedIn: {exc}")
            continue
        except JobSourceError as exc:
            warnings.append(f"{SOURCE_DISPLAY_NAMES.get(source, source)}: {exc}")
            continue
        kept = [
            item
            for item in ext
            if len(item.description) >= MIN_DESCRIPTION and triage.accept(item.title, item.company, item.url)
        ]
        by_source[source] = len(kept)
        groups.append(kept)

    if single_linkedin_error is not None:
        raise _linkedin_http_error(single_linkedin_error)

    found = groups[0] if len(sources) == 1 and groups else _interleave(groups, body.limit)
    if not found and warnings and len(warnings) == len(sources):
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, " · ".join(warnings))

    jobs: list[Job] = []
    new_ids: list[int] = []
    for item in found:
        job = _find_by_url(session, item.url) or triage.saved_twin(item.title, item.company)
        if job is None:
            job = _save_and_analyze(session, _from_external(item))
            new_ids.append(job.id)
        jobs.append(job)

    jobs.sort(key=lambda j: -(j.best_score or 0))
    names, applied = resume_names(session), applied_job_ids(session)
    return JobSearchResult(
        found=len(jobs),
        created=len(new_ids),
        already_saved=len(jobs) - len(new_ids),
        jobs=[job_list_item(j, names, applied) for j in jobs],
        by_source=by_source,
        warnings=warnings,
        new_ids=new_ids,
        skipped=triage.skipped,
    )


@router.post("/search", response_model=JobSearchResult)
def search_jobs(
    body: JobSearch,
    session: Session = Depends(get_session),
    linkedin: LinkedInClient = Depends(get_linkedin_client),
    multi_client: MultiSourceJobClient = Depends(get_multi_source_client),
):
    """Busca vagas nos portais selecionados, salva as novas e analisa cada uma contra todos os currículos."""
    return run_search(body, session, linkedin, multi_client)


@router.get("", response_model=list[JobListItem])
def list_jobs(session: Session = Depends(get_session)):
    names, applied = resume_names(session), applied_job_ids(session)
    jobs = session.exec(select(Job).order_by(Job.created_at.desc())).all()
    return [job_list_item(j, names, applied) for j in jobs]


@router.post("/reanalyze-all", response_model=ReanalyzeAllResult)
def reanalyze_all(session: Session = Depends(get_session)):
    """Recalcula a compatibilidade de todas as vagas salvas com o catálogo atual de skills."""
    jobs_count, resumes_count = reanalyze_all_jobs(session)
    return ReanalyzeAllResult(jobs_reanalyzed=jobs_count, resumes_count=resumes_count)


@router.get("/{job_id}", response_model=JobDetail)
def get_job(job_id: int, session: Session = Depends(get_session)):
    return _detail(session, _get_job_or_404(session, job_id))


@router.post("/{job_id}/analyze", response_model=JobDetail)
def reanalyze_job(job_id: int, session: Session = Depends(get_session)):
    job = _get_job_or_404(session, job_id)
    analyze_job(session, job)
    return _detail(session, job)


def _get_analysis_and_resume(session: Session, job: Job, resume_id: int | None) -> tuple[Analysis, Resume]:
    target_resume_id = resume_id or job.best_resume_id
    if target_resume_id is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Nenhum currículo analisado para esta vaga.")

    analysis = session.exec(
        select(Analysis).where(Analysis.job_id == job.id, Analysis.resume_id == target_resume_id)
    ).first()
    resume = session.get(Resume, target_resume_id)
    if analysis is None or resume is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "Análise não encontrada para este currículo. Clique em Reanalisar primeiro."
        )
    return analysis, resume


@router.post("/{job_id}/ai-review", response_model=AnalysisRead)
def ai_review_job(
    job_id: int,
    resume_id: int | None = None,
    force: bool = False,
    session: Session = Depends(get_session),
    reviewer: AIReviewer = Depends(get_reviewer),
):
    """Gera (ou reaproveita) a revisão crítica com IA para a vaga e um currículo."""
    job = _get_job_or_404(session, job_id)
    analysis, resume = _get_analysis_and_resume(session, job, resume_id)

    if analysis.ai_review is None or force:
        try:
            result = reviewer.review(
                job_title=job.title,
                job_company=job.company,
                job_description=job.description,
                resume_text=resume.text,
                ats_details=analysis.details,
            )
        except AIReviewError as exc:
            raise _ai_http_error(exc) from exc
        analysis.ai_review = result.model_dump()
        session.add(analysis)
        session.commit()
        session.refresh(analysis)

    return AnalysisRead(
        id=analysis.id,
        resume_id=analysis.resume_id,
        resume_name=resume.name,
        score=analysis.score,
        details=analysis.details,
        ai_review=analysis.ai_review,
    )


@router.post("/{job_id}/tailored-pdf")
def tailored_resume_pdf(
    job_id: int,
    resume_id: int | None = None,
    body: TailoredPdfInput | None = None,
    session: Session = Depends(get_session),
    tailor: ResumeTailor = Depends(get_tailor),
):
    """Gera automaticamente uma versão em PDF do currículo adaptada à vaga."""
    job = _get_job_or_404(session, job_id)
    analysis, resume = _get_analysis_and_resume(session, job, resume_id)

    try:
        tailored = tailor.tailor(
            job_title=job.title,
            job_company=job.company,
            job_description=job.description,
            resume_text=resume.text,
            ats_details=analysis.details,
            ai_review=analysis.ai_review,
        )
    except AIReviewError as exc:
        raise _ai_http_error(exc) from exc

    if body and body.custom_summary and body.custom_summary.strip():
        tailored.summary = body.custom_summary.strip()

    pdf_bytes = render_resume_pdf(tailored)
    filename = safe_pdf_filename(job.title)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_job(job_id: int, session: Session = Depends(get_session)):
    _remove_job(session, _get_job_or_404(session, job_id))


@router.post("/{job_id}/dismiss", status_code=status.HTTP_204_NO_CONTENT)
def dismiss_job(job_id: int, session: Session = Depends(get_session)):
    """Descarta a vaga: some da lista e não volta nas próximas buscas."""
    job = _get_job_or_404(session, job_id)
    dismiss(session, job)
    _remove_job(session, job)
