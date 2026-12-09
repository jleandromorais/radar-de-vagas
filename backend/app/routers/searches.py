"""Buscas salvas: guardar as buscas que se repetem e rodar todas com um clique."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from app.database import get_session
from app.models import (
    JobSearch,
    JobSearchResult,
    SavedSearch,
    SavedSearchCreate,
    SavedSearchRead,
    SavedSearchRunAll,
    utcnow,
)
from app.routers.jobs import get_linkedin_client, get_multi_source_client, run_search
from app.services.job_sources import MultiSourceJobClient
from app.services.linkedin import LinkedInClient
from app.services.triage import clean_terms

router = APIRouter(prefix="/searches", tags=["Buscas salvas"])

PERIOD_LABELS = {"24h": "24h", "7d": "7 dias", "30d": "30 dias"}


# ---------- auxiliares ----------

def _get_or_404(session: Session, search_id: int) -> SavedSearch:
    saved = session.get(SavedSearch, search_id)
    if not saved:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Busca salva não encontrada.")
    return saved


def _default_name(body: JobSearch) -> str:
    return " · ".join(part for part in (body.term, body.location or "Brasil", PERIOD_LABELS[body.period]) if part)


def _as_search(saved: SavedSearch) -> JobSearch:
    # Atributo a atributo: depois de um commit o objeto expira e model_dump() viria vazio.
    return JobSearch(
        term=saved.term,
        location=saved.location,
        period=saved.period,
        work_mode=saved.work_mode,
        limit=saved.limit,
        sources=saved.sources,
        exclude=saved.exclude,
    )


def _run(session: Session, saved: SavedSearch, linkedin, multi_client) -> JobSearchResult:
    result = run_search(_as_search(saved), session, linkedin, multi_client)
    saved.last_run_at = utcnow()
    session.add(saved)
    session.commit()
    return result


def _merge(results: list[JobSearchResult], warnings: list[str]) -> JobSearchResult:
    """Junta os resultados de várias buscas sem repetir vaga."""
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


# ---------- rotas ----------

@router.get("", response_model=list[SavedSearchRead])
def list_searches(session: Session = Depends(get_session)):
    return session.exec(select(SavedSearch).order_by(SavedSearch.created_at)).all()


@router.post("", response_model=SavedSearchRead, status_code=status.HTTP_201_CREATED)
def create_search(body: SavedSearchCreate, session: Session = Depends(get_session)):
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


@router.delete("/{search_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_search(search_id: int, session: Session = Depends(get_session)):
    session.delete(_get_or_404(session, search_id))
    session.commit()


@router.post("/run-all", response_model=SavedSearchRunAll)
def run_all_searches(
    session: Session = Depends(get_session),
    linkedin: LinkedInClient = Depends(get_linkedin_client),
    multi_client: MultiSourceJobClient = Depends(get_multi_source_client),
):
    """Roda todas as buscas salvas, uma depois da outra, e devolve as vagas juntas."""
    searches = session.exec(select(SavedSearch).order_by(SavedSearch.created_at)).all()
    results: list[JobSearchResult] = []
    warnings: list[str] = []
    for saved in searches:
        try:
            results.append(_run(session, saved, linkedin, multi_client))
        except HTTPException as exc:
            warnings.append(f"{saved.name}: {exc.detail}")
    return SavedSearchRunAll(searches=len(searches), result=_merge(results, warnings))


@router.post("/{search_id}/run", response_model=JobSearchResult)
def run_saved_search(
    search_id: int,
    session: Session = Depends(get_session),
    linkedin: LinkedInClient = Depends(get_linkedin_client),
    multi_client: MultiSourceJobClient = Depends(get_multi_source_client),
):
    return _run(session, _get_or_404(session, search_id), linkedin, multi_client)
