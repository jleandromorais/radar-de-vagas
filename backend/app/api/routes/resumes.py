from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlmodel import Session

from app.api.deps import get_session
from app.models import Resume
from app.schemas import ResumeRead, ResumeText
from app.services import resume_service

router = APIRouter(prefix="/resumes", tags=["Currículos"])


@router.post("", response_model=ResumeRead, status_code=201)
def upload_resume(
    file: UploadFile = File(...),
    name: str = Form(""),
    session: Session = Depends(get_session),
):
    return resume_service.create_from_file(session, filename=file.filename or "", data=file.file.read(), name=name)


@router.post("/text", response_model=ResumeRead, status_code=201)
def create_resume_from_text(body: ResumeText, session: Session = Depends(get_session)):
    return resume_service.create_from_text(session, body)


@router.get("", response_model=list[ResumeRead])
def list_resumes(session: Session = Depends(get_session)):
    return resume_service.list_resumes(session)


@router.get("/{resume_id}", response_model=Resume)
def get_resume(resume_id: int, session: Session = Depends(get_session)):
    return resume_service.get_resume(session, resume_id)


@router.delete("/{resume_id}", status_code=204)
def delete_resume(resume_id: int, session: Session = Depends(get_session)):
    resume_service.delete_resume(session, resume_id)
