"""Casos de uso de vagas: cadastro manual, importação por URL, busca paralela, revisão IA e PDF."""
from __future__ import annotations

import math
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse

from sqlmodel import Session, select

from app.core.config import settings
from app.core.errors import ExternalServiceError, InvalidInputError, NotFoundError
from app.integrations.ai import AIReviewer, ResumeTailor
from app.integrations.documents import render_resume_pdf, safe_pdf_filename
from app.integrations.jobs import (
    SOURCE_DISPLAY_NAMES,
    ExternalJob,
    JobSourceError,
    LinkedInBrowserClient,
    LinkedInClient,
    LinkedInError,
    LinkedInJob,
    MultiSourceJobClient,
    canonical_url,
    job_id_from_url,
    parse_city_uf,
)
from app.models import Analysis, Application, Job, Resume
from app.repositories import applied_job_ids, job_list_item, resume_names
from app.schemas import (
    AnalysisRead,
    JobDetail,
    JobListItem,
    JobManual,
    JobSearch,
    JobSearchResult,
    ReanalyzeAllResult,
    TailoredPdfInput,
)
from app.services.matching import analyze_job, delete_analyses, reanalyze_all_jobs
from app.services.triage import Triage, dismiss

SUPPORTED_IMPORT_HOSTS = (
    "vagas.com.br",
    "catho.com.br",
    "programathor.com.br",
    "remotive.com",
    "remoteok.com",
    "gupy.io",
    "geekhunter.com.br",
    "infojobs.com.br",
    "github.com",
    "arbeitnow.com",
    "weworkremotely.com",
)
API_SOURCES = {"gupy", "remotive", "remoteok", "github", "arbeitnow", "wwr"}
LINKEDIN_QUOTA = 15


def _get_job_or_404(session: Session, job_id: int) -> Job:
    job = session.get(Job, job_id)
    if not job:
        raise NotFoundError("Vaga não encontrada.")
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
                id=a.id,
                resume_id=a.resume_id,
                resume_name=names.get(a.resume_id, "?"),
                score=a.score,
                details=a.details,
                ai_review=a.ai_review,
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
        application.job_id = None
        session.add(application)
    session.delete(job)
    session.commit()


def _from_linkedin(item: LinkedInJob, source: str) -> Job:
    return Job(
        title=item.title,
        company=item.company,
        location=item.location,
        url=item.url,
        description=item.description,
        posted_at=item.posted_at,
        source=source,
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


def _quota(source: str, sources: list[str], limit: int) -> int:
    if len(sources) == 1 or source in API_SOURCES:
        return limit
    if source == "linkedin":
        return min(limit, LINKEDIN_QUOTA)
    return min(limit, max(3, math.ceil(limit / len(sources)) + 2))


def _search_linkedin(
    linkedin: LinkedInClient | LinkedInBrowserClient, body: JobSearch, quota: int
) -> list[ExternalJob]:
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


def _fetch_source(
    source: str,
    body: JobSearch,
    quota: int,
    linkedin: LinkedInClient | LinkedInBrowserClient,
    multi_client: MultiSourceJobClient,
) -> tuple[list[ExternalJob] | None, LinkedInError | None, JobSourceError | None]:
    try:
        if source == "linkedin":
            return _search_linkedin(linkedin, body, quota), None, None
        items = multi_client.search_source(
            source,
            term=body.term,
            location=body.location,
            period=body.period,
            work_mode=body.mode,
            limit=quota,
        )
        return items, None, None
    except LinkedInError as exc:
        return None, exc, None
    except JobSourceError as exc:
        return None, None, exc


def _get_analysis_and_resume(session: Session, job: Job, resume_id: int | None) -> tuple[Analysis, Resume]:
    target_resume_id = resume_id or job.best_resume_id
    if target_resume_id is None:
        raise NotFoundError("Nenhum currículo analisado para esta vaga.")

    analysis = session.exec(
        select(Analysis).where(Analysis.job_id == job.id, Analysis.resume_id == target_resume_id)
    ).first()
    resume = session.get(Resume, target_resume_id)
    if analysis is None or resume is None:
        raise NotFoundError("Análise não encontrada para este currículo. Clique em Reanalisar primeiro.")
    return analysis, resume


# ---------- casos de uso ----------

def create_manual_job(session: Session, body: JobManual) -> JobDetail:
    if len(body.description.strip()) < settings.min_text_length:
        raise InvalidInputError("Cole a descrição completa da vaga (mínimo 50 caracteres).")
    job = _save_and_analyze(session, Job(**body.model_dump(), source="manual"))
    return _detail(session, job)


def import_job_from_url(
    session: Session,
    raw_url: str,
    linkedin: LinkedInClient | LinkedInBrowserClient,
    multi_client: MultiSourceJobClient,
) -> JobDetail:
    clean_url = raw_url.strip()
    if "linkedin.com" in urlparse(clean_url).netloc.lower():
        try:
            url = canonical_url(job_id_from_url(clean_url))
        except ValueError as exc:
            raise InvalidInputError(str(exc)) from exc
        if existing := _find_by_url(session, url):
            return _detail(session, existing)
        item = linkedin.fetch_job(url)
        return _detail(session, _save_and_analyze(session, _from_linkedin(item, source="url")))

    if not _is_supported_external_url(clean_url):
        raise InvalidInputError(
            "Link não reconhecido. Use um link de vaga do LinkedIn, Vagas.com, Catho, ProgramaThor, Gupy "
            "ou cole a descrição manualmente."
        )
    if existing := _find_by_url(session, clean_url):
        return _detail(session, existing)
    external = multi_client.fetch_url(clean_url)
    return _detail(session, _save_and_analyze(session, _from_external(external)))


def run_search(
    body: JobSearch,
    session: Session,
    linkedin: LinkedInClient | LinkedInBrowserClient,
    multi_client: MultiSourceJobClient,
) -> JobSearchResult:
    sources = list(dict.fromkeys(body.sources))
    triage = Triage(session, body.exclude)

    results_by_source: dict[str, tuple[list[ExternalJob] | None, LinkedInError | None, JobSourceError | None]] = {}
    if len(sources) == 1:
        source = sources[0]
        results_by_source[source] = _fetch_source(
            source, body, _quota(source, sources, body.limit), linkedin, multi_client
        )
    else:
        with ThreadPoolExecutor(max_workers=min(len(sources), 6)) as pool:
            futures = {
                source: pool.submit(
                    _fetch_source, source, body, _quota(source, sources, body.limit), linkedin, multi_client
                )
                for source in sources
            }
            for source, future in futures.items():
                results_by_source[source] = future.result()

    groups: list[list[ExternalJob]] = []
    by_source: dict[str, int] = {source: 0 for source in sources}
    warnings: list[str] = []
    single_linkedin_error: LinkedInError | None = None

    for source in sources:
        ext, li_err, src_err = results_by_source[source]
        if li_err is not None:
            if len(sources) == 1:
                single_linkedin_error = li_err
            else:
                warnings.append(f"LinkedIn: {li_err}")
            continue
        if src_err is not None:
            warnings.append(f"{SOURCE_DISPLAY_NAMES.get(source, source)}: {src_err}")
            continue
        kept = [
            item
            for item in (ext or [])
            if len(item.description) >= settings.min_text_length and triage.accept(item.title, item.company, item.url)
        ]
        by_source[source] = len(kept)
        groups.append(kept)

    if single_linkedin_error is not None:
        raise single_linkedin_error

    found = groups[0] if len(sources) == 1 and groups else _interleave(groups, body.limit)
    if not found and warnings and len(warnings) == len(sources):
        raise ExternalServiceError(" · ".join(warnings))

    jobs: list[Job] = []
    new_ids: list[int] = []
    for item in found:
        job = _find_by_url(session, item.url) or triage.saved_twin(item.title, item.company)
        if job is None:
            job = _save_and_analyze(session, _from_external(item))
            new_ids.append(job.id)
        elif len(item.description) > int(len(job.description) * 1.2):
            job.description = item.description
            if not job.location and item.location:
                job.location = item.location
            if not job.company and item.company:
                job.company = item.company
            session.add(job)
            session.commit()
            analyze_job(session, job)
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


def list_jobs(session: Session) -> list[JobListItem]:
    names, applied = resume_names(session), applied_job_ids(session)
    jobs = session.exec(select(Job).order_by(Job.created_at.desc())).all()
    return [job_list_item(j, names, applied) for j in jobs]


def reanalyze_all(session: Session) -> ReanalyzeAllResult:
    jobs_count, resumes_count = reanalyze_all_jobs(session)
    return ReanalyzeAllResult(jobs_reanalyzed=jobs_count, resumes_count=resumes_count)


def get_job(session: Session, job_id: int) -> JobDetail:
    return _detail(session, _get_job_or_404(session, job_id))


def toggle_favorite(session: Session, job_id: int) -> JobListItem:
    job = _get_job_or_404(session, job_id)
    job.favorite = not job.favorite
    session.add(job)
    session.commit()
    session.refresh(job)
    return job_list_item(job, resume_names(session), applied_job_ids(session))


def reanalyze_job(session: Session, job_id: int) -> JobDetail:
    job = _get_job_or_404(session, job_id)
    analyze_job(session, job)
    return _detail(session, job)


def ai_review_job(
    session: Session,
    job_id: int,
    *,
    resume_id: int | None = None,
    force: bool = False,
    reviewer: AIReviewer,
) -> AnalysisRead:
    job = _get_job_or_404(session, job_id)
    analysis, resume = _get_analysis_and_resume(session, job, resume_id)

    if analysis.ai_review is None or force:
        result = reviewer.review(
            job_title=job.title,
            job_company=job.company,
            job_description=job.description,
            resume_text=resume.text,
            ats_details=analysis.details,
        )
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


def generate_tailored_pdf(
    session: Session,
    job_id: int,
    *,
    resume_id: int | None = None,
    body: TailoredPdfInput | None = None,
    tailor: ResumeTailor,
) -> tuple[bytes, str]:
    job = _get_job_or_404(session, job_id)
    analysis, resume = _get_analysis_and_resume(session, job, resume_id)

    tailored = tailor.tailor(
        job_title=job.title,
        job_company=job.company,
        job_description=job.description,
        resume_text=resume.text,
        ats_details=analysis.details,
        ai_review=analysis.ai_review,
    )
    if body and body.custom_summary and body.custom_summary.strip():
        tailored.summary = body.custom_summary.strip()

    return render_resume_pdf(tailored), safe_pdf_filename(job.title)


def delete_job(session: Session, job_id: int) -> None:
    _remove_job(session, _get_job_or_404(session, job_id))


def dismiss_job(session: Session, job_id: int) -> None:
    job = _get_job_or_404(session, job_id)
    dismiss(session, job)
    _remove_job(session, job)
