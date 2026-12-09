from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlmodel import Session

from app.database import get_session
from app.models import DismissTermInput, SkillCreate, SkillRead, SkillSuggestion, SkillUpdate
from app.services.ai_review import AIReviewError, AIReviewNotConfigured, AIReviewRateLimit
from app.services.skill_catalog import (
    SKILL_CATEGORIES,
    SkillDiscoverer,
    create_skill,
    delete_skill,
    discover_skills_with_ai,
    dismiss_term,
    get_skill_discoverer,
    list_skills,
    suggest_skills_from_jobs,
    update_skill,
)

router = APIRouter(prefix="/skills", tags=["Habilidades"])


def get_discoverer() -> SkillDiscoverer:
    """Provedor de descoberta de skills com IA (injetável nos testes)."""
    try:
        return get_skill_discoverer()
    except AIReviewNotConfigured as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc


def _ai_http_error(exc: AIReviewError) -> HTTPException:
    if isinstance(exc, AIReviewNotConfigured):
        code = status.HTTP_503_SERVICE_UNAVAILABLE
    elif isinstance(exc, AIReviewRateLimit):
        code = status.HTTP_429_TOO_MANY_REQUESTS
    else:
        code = status.HTTP_502_BAD_GATEWAY
    return HTTPException(code, str(exc))


@router.get("/categories", response_model=list[str])
def get_categories():
    return list(SKILL_CATEGORIES)


@router.get("/suggestions", response_model=list[SkillSuggestion])
def list_suggestions(
    job_id: int | None = None,
    limit: int = Query(default=20, ge=1, le=50),
    session: Session = Depends(get_session),
):
    """Sugere termos frequentes das vagas salvas que ainda não existem no catálogo."""
    return suggest_skills_from_jobs(session, job_id=job_id, limit=limit)


@router.post("/discover-ai", response_model=list[SkillSuggestion])
def discover_with_ai(
    job_id: int | None = None,
    limit: int = Query(default=12, ge=1, le=30),
    session: Session = Depends(get_session),
    discoverer: SkillDiscoverer = Depends(get_discoverer),
):
    """Usa o Gemini para sugerir habilidades técnicas das vagas ainda fora do catálogo."""
    try:
        return discover_skills_with_ai(session, discoverer=discoverer, job_id=job_id, limit=limit)
    except AIReviewError as exc:
        raise _ai_http_error(exc) from exc


@router.post("/dismiss", status_code=status.HTTP_204_NO_CONTENT)
def dismiss_suggestion(body: DismissTermInput, session: Session = Depends(get_session)):
    try:
        dismiss_term(session, body.term)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc


@router.get("", response_model=list[SkillRead])
def get_skills(session: Session = Depends(get_session)):
    return list_skills(session)


@router.post("", response_model=SkillRead, status_code=status.HTTP_201_CREATED)
def add_skill(body: SkillCreate, session: Session = Depends(get_session)):
    try:
        return create_skill(session, body)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    except FileExistsError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc


@router.patch("/{skill_id}", response_model=SkillRead)
def patch_skill(skill_id: int, body: SkillUpdate, session: Session = Depends(get_session)):
    try:
        return update_skill(session, skill_id, body)
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    except FileExistsError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc


@router.delete("/{skill_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_skill(skill_id: int, session: Session = Depends(get_session)):
    try:
        delete_skill(session, skill_id)
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
