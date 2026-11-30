from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlmodel import Session, col, or_, select

from app.database import get_session
from app.models import (
    Application,
    ApplicationCreate,
    ApplicationRead,
    ApplicationStatus,
    ApplicationUpdate,
    Job,
    Resume,
    utcnow,
)
from app.services.queries import analysis_for, resume_names

router = APIRouter(prefix="/applications", tags=["Candidaturas"])


# ---------- auxiliares ----------

def _get_or_404(session: Session, application_id: int) -> Application:
    application = session.get(Application, application_id)
    if not application:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Candidatura não encontrada.")
    return application


def _check_resume(session: Session, resume_id: int | None) -> None:
    if resume_id is not None and not session.get(Resume, resume_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Currículo não encontrado.")


def _score(session: Session, job_id: int | None, resume_id: int | None) -> float | None:
    if job_id is None or resume_id is None:
        return None
    analysis = analysis_for(session, job_id, resume_id)
    return analysis.score if analysis else None


def _to_read(application: Application, names: dict[int, str]) -> ApplicationRead:
    return ApplicationRead(**application.model_dump(), resume_name=names.get(application.resume_id))


def _from_job(session: Session, body: ApplicationCreate) -> Application:
    job = session.get(Job, body.job_id)
    if not job:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Vaga não encontrada.")
    if session.exec(select(Application).where(Application.job_id == job.id)).first():
        raise HTTPException(status.HTTP_409_CONFLICT, "Você já registrou uma candidatura para esta vaga.")

    resume_id = body.resume_id or job.best_resume_id
    return Application(
        **body.model_dump(exclude={"company", "role", "url", "resume_id", "applied_at"}),
        company=body.company or job.company or "Empresa não informada",
        role=body.role or job.title,
        url=body.url or job.url,
        resume_id=resume_id,
        score=_score(session, job.id, resume_id),
    )


def _manual(body: ApplicationCreate) -> Application:
    if not (body.company and body.role):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Informe a empresa e o cargo.")
    return Application(**body.model_dump(exclude={"applied_at"}))


# ---------- rotas ----------

@router.post("", response_model=ApplicationRead, status_code=status.HTTP_201_CREATED)
def create_application(body: ApplicationCreate, session: Session = Depends(get_session)):
    """Registra um envio. Com `job_id`, empresa, cargo, link, currículo e nota vêm da vaga."""
    _check_resume(session, body.resume_id)
    application = _from_job(session, body) if body.job_id else _manual(body)
    if body.applied_at:
        application.applied_at = body.applied_at
    session.add(application)
    session.commit()
    session.refresh(application)
    return _to_read(application, resume_names(session))


@router.get("", response_model=list[ApplicationRead])
def list_applications(
    status_filter: ApplicationStatus | None = Query(None, alias="status"),
    resume_id: int | None = None,
    q: str | None = None,
    session: Session = Depends(get_session),
):
    """Lista do envio mais recente para o mais antigo. `q` procura na empresa e no cargo."""
    query = select(Application)
    if status_filter:
        query = query.where(Application.status == status_filter)
    if resume_id is not None:
        query = query.where(Application.resume_id == resume_id)
    if q:
        pattern = f"%{q.strip()}%"
        query = query.where(or_(col(Application.company).ilike(pattern), col(Application.role).ilike(pattern)))
    query = query.order_by(col(Application.applied_at).desc(), col(Application.id).desc())

    names = resume_names(session)
    return [_to_read(a, names) for a in session.exec(query)]


@router.get("/{application_id}", response_model=ApplicationRead)
def get_application(application_id: int, session: Session = Depends(get_session)):
    return _to_read(_get_or_404(session, application_id), resume_names(session))


@router.patch("/{application_id}", response_model=ApplicationRead)
def update_application(application_id: int, body: ApplicationUpdate, session: Session = Depends(get_session)):
    application = _get_or_404(session, application_id)
    changes = body.model_dump(exclude_unset=True)
    _check_resume(session, changes.get("resume_id"))

    for field, value in changes.items():
        setattr(application, field, value)
    if "resume_id" in changes:
        application.score = _score(session, application.job_id, application.resume_id)
    application.updated_at = utcnow()

    session.add(application)
    session.commit()
    session.refresh(application)
    return _to_read(application, resume_names(session))


@router.delete("/{application_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_application(application_id: int, session: Session = Depends(get_session)):
    session.delete(_get_or_404(session, application_id))
    session.commit()
