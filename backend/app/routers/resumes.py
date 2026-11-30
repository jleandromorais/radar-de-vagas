from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlmodel import Session, select

from app.database import get_session
from app.models import Application, Job, Resume, ResumeRead, ResumeText
from app.services.matching import analyze_resume_against_all_jobs, delete_analyses, recompute_best
from app.services.parser import clean_text, extract_text

router = APIRouter(prefix="/resumes", tags=["Currículos"])

MAX_FILE_BYTES = 5 * 1024 * 1024


def _to_read(r: Resume) -> ResumeRead:
    return ResumeRead(
        id=r.id, name=r.name, filename=r.filename, created_at=r.created_at,
        word_count=len(r.text.split()), preview=r.text[:300],
    )


def _save(session: Session, resume: Resume) -> ResumeRead:
    session.add(resume)
    session.commit()
    session.refresh(resume)
    analyze_resume_against_all_jobs(session, resume)
    return _to_read(resume)


@router.post("", response_model=ResumeRead, status_code=201)
def upload_resume(
    file: UploadFile = File(...),
    name: str = Form(""),
    session: Session = Depends(get_session),
):
    data = file.file.read()
    if len(data) > MAX_FILE_BYTES:
        raise HTTPException(413, "Arquivo maior que 5 MB.")
    try:
        text = extract_text(file.filename or "", data)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    resume = Resume(name=name.strip() or (file.filename or "Currículo"), filename=file.filename, text=text)
    return _save(session, resume)


@router.post("/text", response_model=ResumeRead, status_code=201)
def create_resume_from_text(body: ResumeText, session: Session = Depends(get_session)):
    text = clean_text(body.text)
    if len(text) < 50:
        raise HTTPException(422, "Texto muito curto para ser um currículo.")
    return _save(session, Resume(name=body.name.strip() or "Currículo", text=text))


@router.get("", response_model=list[ResumeRead])
def list_resumes(session: Session = Depends(get_session)):
    return [_to_read(r) for r in session.exec(select(Resume).order_by(Resume.created_at.desc()))]


@router.get("/{resume_id}", response_model=Resume)
def get_resume(resume_id: int, session: Session = Depends(get_session)):
    resume = session.get(Resume, resume_id)
    if not resume:
        raise HTTPException(404, "Currículo não encontrado.")
    return resume


@router.delete("/{resume_id}", status_code=204)
def delete_resume(resume_id: int, session: Session = Depends(get_session)):
    resume = session.get(Resume, resume_id)
    if not resume:
        raise HTTPException(404, "Currículo não encontrado.")
    delete_analyses(session, resume_id=resume_id)
    for application in session.exec(select(Application).where(Application.resume_id == resume_id)):
        application.resume_id = None  # mantém o histórico de candidaturas
        session.add(application)
    session.delete(resume)
    session.flush()
    for job in session.exec(select(Job).where(Job.best_resume_id == resume_id)):
        recompute_best(session, job)
    session.commit()
