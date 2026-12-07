from fastapi import APIRouter, status
from sqlmodel import SQLModel

from app.services.linkedin_browser import Status, session

router = APIRouter(prefix="/linkedin", tags=["LinkedIn"])


class LinkedInStatus(SQLModel):
    status: Status
    last_error: str | None


def _current() -> LinkedInStatus:
    return LinkedInStatus(status=session.status, last_error=session.last_error)


@router.get("/status", response_model=LinkedInStatus)
def get_status():
    """`conectado`: as buscas usam a sua conta. `desconectado`: usam as páginas públicas."""
    return _current()


@router.post("/connect", response_model=LinkedInStatus, status_code=status.HTTP_202_ACCEPTED)
def connect():
    """Abre o Chrome na tela de login do LinkedIn. Você entra normalmente; a senha não passa pelo sistema."""
    session.start_login()
    return _current()


@router.delete("/session", status_code=status.HTTP_204_NO_CONTENT)
def disconnect():
    """Apaga a sessão salva neste computador."""
    session.disconnect()
