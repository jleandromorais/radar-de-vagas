"""Senha de acesso: na nuvem, só quem envia a senha certa no cabeçalho X-Access-Key usa a API."""
from __future__ import annotations

import secrets

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.core.config import access_password

ACCESS_HEADER = "X-Access-Key"
PUBLIC_PATHS = frozenset({"/health"})


def install_access_guard(app: FastAPI) -> None:
    """Registre antes do CORS, para que a resposta 401 também leve os cabeçalhos de CORS."""

    @app.middleware("http")
    async def require_access_key(request: Request, call_next):
        password = access_password()
        if not password or request.method == "OPTIONS" or request.url.path in PUBLIC_PATHS:
            return await call_next(request)
        sent = request.headers.get(ACCESS_HEADER, "")
        if not secrets.compare_digest(sent.encode(), password.encode()):
            return JSONResponse(
                status_code=401,
                content={"detail": "Senha de acesso inválida.", "code": "access_required"},
            )
        return await call_next(request)

    @app.get("/auth/check", status_code=204, tags=["Sistema"])
    def check_access() -> None:
        """Responde 204 quando a senha enviada está certa (ou quando não há senha)."""
