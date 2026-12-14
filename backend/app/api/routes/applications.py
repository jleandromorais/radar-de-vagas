from fastapi import APIRouter, Depends, Query, status
from sqlmodel import Session

from app.api.deps import get_session
from app.domain.application_status import ApplicationStatus
from app.schemas import ApplicationCreate, ApplicationRead, ApplicationUpdate
from app.services import application_service

router = APIRouter(prefix="/applications", tags=["Candidaturas"])


@router.post("", response_model=ApplicationRead, status_code=status.HTTP_201_CREATED)
def create_application(body: ApplicationCreate, session: Session = Depends(get_session)):
    """Registra um envio. Com `job_id`, empresa, cargo, link, currículo e nota vêm da vaga."""
    return application_service.create_application(session, body)


@router.get("", response_model=list[ApplicationRead])
def list_applications(
    status_filter: ApplicationStatus | None = Query(None, alias="status"),
    resume_id: int | None = None,
    q: str | None = None,
    session: Session = Depends(get_session),
):
    """Lista do envio mais recente para o mais antigo. `q` procura na empresa e no cargo."""
    return application_service.list_applications(session, status_filter=status_filter, resume_id=resume_id, q=q)


@router.get("/{application_id}", response_model=ApplicationRead)
def get_application(application_id: int, session: Session = Depends(get_session)):
    return application_service.get_application(session, application_id)


@router.patch("/{application_id}", response_model=ApplicationRead)
def update_application(application_id: int, body: ApplicationUpdate, session: Session = Depends(get_session)):
    return application_service.update_application(session, application_id, body)


@router.delete("/{application_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_application(application_id: int, session: Session = Depends(get_session)):
    application_service.delete_application(session, application_id)
