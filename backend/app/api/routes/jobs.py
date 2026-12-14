from fastapi import APIRouter, Depends, Response, status
from sqlmodel import Session

from app.api.deps import get_linkedin_client, get_multi_source_client, get_reviewer, get_session, get_tailor
from app.integrations.ai import AIReviewer, ResumeTailor
from app.integrations.jobs import LinkedInClient, MultiSourceJobClient
from app.schemas import (
    AnalysisRead,
    JobDetail,
    JobImportUrl,
    JobListItem,
    JobManual,
    JobSearch,
    JobSearchResult,
    ReanalyzeAllResult,
    TailoredPdfInput,
)
from app.services import job_service

router = APIRouter(prefix="/jobs", tags=["Vagas"])


@router.post("/manual", response_model=JobDetail, status_code=status.HTTP_201_CREATED)
def create_manual_job(body: JobManual, session: Session = Depends(get_session)):
    return job_service.create_manual_job(session, body)


@router.post("/import-url", response_model=JobDetail)
def import_job_from_url(
    body: JobImportUrl,
    session: Session = Depends(get_session),
    linkedin: LinkedInClient = Depends(get_linkedin_client),
    multi_client: MultiSourceJobClient = Depends(get_multi_source_client),
):
    return job_service.import_job_from_url(session, body.url, linkedin, multi_client)


@router.post("/search", response_model=JobSearchResult)
def search_jobs(
    body: JobSearch,
    session: Session = Depends(get_session),
    linkedin: LinkedInClient = Depends(get_linkedin_client),
    multi_client: MultiSourceJobClient = Depends(get_multi_source_client),
):
    return job_service.run_search(body, session, linkedin, multi_client)


@router.get("", response_model=list[JobListItem])
def list_jobs(session: Session = Depends(get_session)):
    return job_service.list_jobs(session)


@router.post("/reanalyze-all", response_model=ReanalyzeAllResult)
def reanalyze_all(session: Session = Depends(get_session)):
    return job_service.reanalyze_all(session)


@router.get("/{job_id}", response_model=JobDetail)
def get_job(job_id: int, session: Session = Depends(get_session)):
    return job_service.get_job(session, job_id)


@router.post("/{job_id}/favorite", response_model=JobListItem)
def toggle_favorite_job(job_id: int, session: Session = Depends(get_session)):
    return job_service.toggle_favorite(session, job_id)


@router.post("/{job_id}/analyze", response_model=JobDetail)
def reanalyze_job(job_id: int, session: Session = Depends(get_session)):
    return job_service.reanalyze_job(session, job_id)


@router.post("/{job_id}/ai-review", response_model=AnalysisRead)
def ai_review_job(
    job_id: int,
    resume_id: int | None = None,
    force: bool = False,
    session: Session = Depends(get_session),
    reviewer: AIReviewer = Depends(get_reviewer),
):
    return job_service.ai_review_job(session, job_id, resume_id=resume_id, force=force, reviewer=reviewer)


@router.post("/{job_id}/tailored-pdf")
def tailored_resume_pdf(
    job_id: int,
    resume_id: int | None = None,
    body: TailoredPdfInput | None = None,
    session: Session = Depends(get_session),
    tailor: ResumeTailor = Depends(get_tailor),
):
    pdf_bytes, filename = job_service.generate_tailored_pdf(
        session, job_id, resume_id=resume_id, body=body, tailor=tailor
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_job(job_id: int, session: Session = Depends(get_session)):
    job_service.delete_job(session, job_id)


@router.post("/{job_id}/dismiss", status_code=status.HTTP_204_NO_CONTENT)
def dismiss_job(job_id: int, session: Session = Depends(get_session)):
    job_service.dismiss_job(session, job_id)
