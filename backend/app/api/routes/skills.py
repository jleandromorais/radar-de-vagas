from fastapi import APIRouter, Depends, Query, status
from sqlmodel import Session

from app.api.deps import get_discoverer, get_session
from app.schemas import DismissTermInput, SkillCreate, SkillRead, SkillSuggestion, SkillUpdate
from app.services.skill_catalog import (
    SKILL_CATEGORIES,
    SkillDiscoverer,
    create_skill,
    delete_skill,
    discover_skills_with_ai,
    dismiss_term,
    list_skills,
    suggest_skills_from_jobs,
    update_skill,
)

router = APIRouter(prefix="/skills", tags=["Habilidades"])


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
    return discover_skills_with_ai(session, discoverer=discoverer, job_id=job_id, limit=limit)


@router.post("/dismiss", status_code=status.HTTP_204_NO_CONTENT)
def dismiss_suggestion(body: DismissTermInput, session: Session = Depends(get_session)):
    dismiss_term(session, body.term)


@router.get("", response_model=list[SkillRead])
def get_skills(session: Session = Depends(get_session)):
    return list_skills(session)


@router.post("", response_model=SkillRead, status_code=status.HTTP_201_CREATED)
def add_skill(body: SkillCreate, session: Session = Depends(get_session)):
    return create_skill(session, body)


@router.patch("/{skill_id}", response_model=SkillRead)
def patch_skill(skill_id: int, body: SkillUpdate, session: Session = Depends(get_session)):
    return update_skill(session, skill_id, body)


@router.delete("/{skill_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_skill(skill_id: int, session: Session = Depends(get_session)):
    delete_skill(session, skill_id)
