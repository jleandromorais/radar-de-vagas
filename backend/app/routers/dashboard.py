from fastapi import APIRouter, Depends
from sqlmodel import Session

from app.database import get_session
from app.models import DashboardData
from app.services.dashboard import build_dashboard

router = APIRouter(prefix="/dashboard", tags=["Painel"])


@router.get("", response_model=DashboardData)
def get_dashboard(session: Session = Depends(get_session)):
    return build_dashboard(session)
