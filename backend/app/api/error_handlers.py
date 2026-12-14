"""Tradutores globais de exceções de domínio e integrações para respostas HTTP."""
from __future__ import annotations

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.core.errors import (
    AuthRequiredError,
    ConflictError,
    DomainError,
    ExternalServiceError,
    InvalidInputError,
    NotFoundError,
    PayloadTooLargeError,
    RateLimitedError,
    ServiceUnavailableError,
)
from app.integrations.ai import AIReviewError, AIReviewNotConfigured, AIReviewRateLimit
from app.integrations.jobs import JobSourceError, LinkedInBlocked, LinkedInError, LinkedInLoginRequired

ERROR_STATUS_MAP: tuple[tuple[type[Exception], int], ...] = (
    (NotFoundError, status.HTTP_404_NOT_FOUND),
    (ConflictError, status.HTTP_409_CONFLICT),
    (InvalidInputError, status.HTTP_422_UNPROCESSABLE_CONTENT),
    (PayloadTooLargeError, status.HTTP_413_CONTENT_TOO_LARGE),
    (AuthRequiredError, status.HTTP_401_UNAUTHORIZED),
    (RateLimitedError, status.HTTP_429_TOO_MANY_REQUESTS),
    (ServiceUnavailableError, status.HTTP_503_SERVICE_UNAVAILABLE),
    (ExternalServiceError, status.HTTP_502_BAD_GATEWAY),
    (AIReviewNotConfigured, status.HTTP_503_SERVICE_UNAVAILABLE),
    (AIReviewRateLimit, status.HTTP_429_TOO_MANY_REQUESTS),
    (AIReviewError, status.HTTP_502_BAD_GATEWAY),
    (LinkedInLoginRequired, status.HTTP_401_UNAUTHORIZED),
    (LinkedInBlocked, status.HTTP_429_TOO_MANY_REQUESTS),
    (LinkedInError, status.HTTP_502_BAD_GATEWAY),
    (JobSourceError, status.HTTP_502_BAD_GATEWAY),
)


def _status_for(exc: Exception) -> int:
    for exc_type, code in ERROR_STATUS_MAP:
        if isinstance(exc, exc_type):
            return code
    return status.HTTP_500_INTERNAL_SERVER_ERROR


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(DomainError)
    @app.exception_handler(AIReviewError)
    @app.exception_handler(LinkedInError)
    @app.exception_handler(JobSourceError)
    async def handle_known_errors(_: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(status_code=_status_for(exc), content={"detail": str(exc)})
