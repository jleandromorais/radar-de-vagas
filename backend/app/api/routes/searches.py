from fastapi import APIRouter, Depends, status
from sqlmodel import Session

from app.api.deps import get_linkedin_client, get_multi_source_client, get_session
from app.integrations.jobs import LinkedInClient, MultiSourceJobClient
from app.schemas import JobSearchResult, SavedSearchCreate, SavedSearchRead, SavedSearchRunAll
from app.services import search_service

router = APIRouter(prefix="/searches", tags=["Buscas salvas"])


@router.get("", response_model=list[SavedSearchRead])
def list_searches(session: Session = Depends(get_session)):
    return search_service.list_searches(session)


@router.post("", response_model=SavedSearchRead, status_code=status.HTTP_201_CREATED)
def create_search(body: SavedSearchCreate, session: Session = Depends(get_session)):
    return search_service.create_search(session, body)


@router.delete("/{search_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_search(search_id: int, session: Session = Depends(get_session)):
    search_service.delete_search(session, search_id)


@router.post("/run-all", response_model=SavedSearchRunAll)
def run_all_searches(
    session: Session = Depends(get_session),
    linkedin: LinkedInClient = Depends(get_linkedin_client),
    multi_client: MultiSourceJobClient = Depends(get_multi_source_client),
):
    return search_service.run_all_searches(session, linkedin, multi_client)


@router.post("/{search_id}/run", response_model=JobSearchResult)
def run_saved_search(
    search_id: int,
    session: Session = Depends(get_session),
    linkedin: LinkedInClient = Depends(get_linkedin_client),
    multi_client: MultiSourceJobClient = Depends(get_multi_source_client),
):
    return search_service.run_saved_search(session, search_id, linkedin, multi_client)
