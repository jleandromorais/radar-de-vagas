"""Tipos de domínio puros (sem dependência de FastAPI nem de banco)."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

ApplicationStatus = Literal["enviado", "em_analise", "entrevista", "oferta", "recusado", "sem_resposta"]
APPLICATION_STATUSES: tuple[str, ...] = ApplicationStatus.__args__
RESPONDED_STATUSES: frozenset[str] = frozenset({"entrevista", "oferta", "recusado"})
INTERVIEW_STATUSES: frozenset[str] = frozenset({"entrevista", "oferta"})

SearchSource = Literal[
    "linkedin", "gupy", "vagas", "catho", "programathor", "github", "remotive", "remoteok", "arbeitnow", "wwr"
]
WorkMode = Literal["todos", "presencial", "remoto"]


def utcnow() -> datetime:
    return datetime.now(UTC)
