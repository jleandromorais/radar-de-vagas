"""Casos de uso de buscas salvas (independente de HTTP/FastAPI)."""
from __future__ import annotations

from sqlmodel import Session, select

from app.core.errors import DomainError, NotFoundError
from app.domain.application_status import utcnow
from app.integrations.jobs import (
    JobSourceError,
    LinkedInBrowserClient,
    LinkedInClient,
    LinkedInError,
    MultiSourceJobClient,
)
from app.models import SavedSearch
from app.schemas import JobSearch, JobSearchResult, SavedSearchCreate, SavedSearchRunAll
from app.services.job_service import run_search
from app.services.triage import clean_terms

PERIOD_LABELS = {"24h": "24h", "7d": "7 dias", "30d": "30 dias"}


def _get_or_404(session: Session, search_id: int) -> SavedSearch:
    saved = session.get(SavedSearch, search_id)
    if not saved:
        raise NotFoundError("Busca salva não encontrada.")
    return saved


def _default_name(body: JobSearch) -> str:
    return " · ".join(part for part in (body.term, body.location or "Brasil", PERIOD_LABELS[body.period]) if part)


def _as_search(saved: SavedSearch) -> JobSearch:
    return JobSearch(
        term=saved.term,
        location=saved.location,
        period=saved.period,
        work_mode=saved.work_mode,
        limit=saved.limit,
        sources=saved.sources,
        exclude=saved.exclude,
    )


def _run(
    session: Session,
    saved: SavedSearch,
    linkedin: LinkedInClient | LinkedInBrowserClient,
    multi_client: MultiSourceJobClient,
) -> JobSearchResult:
    result = run_search(_as_search(saved), session, linkedin, multi_client)
    saved.last_run_at = utcnow()
    session.add(saved)
    session.commit()
    return result


def _merge(results: list[JobSearchResult], warnings: list[str]) -> JobSearchResult:
    jobs = {job.id: job for result in results for job in result.jobs}
    new_ids = list(dict.fromkeys(job_id for result in results for job_id in result.new_ids))
    by_source: dict[str, int] = {}
    for result in results:
        for source, count in result.by_source.items():
            by_source[source] = by_source.get(source, 0) + count
    ordered = sorted(jobs.values(), key=lambda job: -(job.best_score or 0))
    return JobSearchResult(
        found=len(ordered),
        created=len(new_ids),
        already_saved=len(ordered) - len(new_ids),
        jobs=ordered,
        by_source=by_source,
        warnings=warnings + [w for result in results for w in result.warnings],
        new_ids=new_ids,
        skipped=sum(result.skipped for result in results),
    )


def list_searches(session: Session) -> list[SavedSearch]:
    return list(session.exec(select(SavedSearch).order_by(SavedSearch.created_at)).all())


def create_search(session: Session, body: SavedSearchCreate) -> SavedSearch:
    saved = SavedSearch(
        **body.model_dump(exclude={"name", "remote", "work_mode", "exclude"}),
        name=(body.name or "").strip() or _default_name(body),
        work_mode=body.mode,
        exclude=clean_terms(body.exclude),
    )
    session.add(saved)
    session.commit()
    session.refresh(saved)
    return saved


def delete_search(session: Session, search_id: int) -> None:
    session.delete(_get_or_404(session, search_id))
    session.commit()


def run_all_searches(
    session: Session,
    linkedin: LinkedInClient | LinkedInBrowserClient,
    multi_client: MultiSourceJobClient,
) -> SavedSearchRunAll:
    searches = list_searches(session)
    results: list[JobSearchResult] = []
    warnings: list[str] = []
    for saved in searches:
        try:
            results.append(_run(session, saved, linkedin, multi_client))
        except (DomainError, LinkedInError, JobSourceError) as exc:
            warnings.append(f"{saved.name}: {exc}")
    return SavedSearchRunAll(searches=len(searches), result=_merge(results, warnings))


def run_saved_search(
    session: Session,
    search_id: int,
    linkedin: LinkedInClient | LinkedInBrowserClient,
    multi_client: MultiSourceJobClient,
) -> JobSearchResult:
    return _run(session, _get_or_404(session, search_id), linkedin, multi_client)
