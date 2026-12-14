"""Exceções de domínio independentes de HTTP/FastAPI.

A camada `api/error_handlers.py` traduz cada erro para o status HTTP correspondente.
"""
from __future__ import annotations


class DomainError(Exception):
    """Base para erros de negócio e de integração."""

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class NotFoundError(DomainError):
    """Recurso solicitado não existe (HTTP 404)."""


class ConflictError(DomainError):
    """Conflito de estado ou duplicidade (HTTP 409)."""


class InvalidInputError(DomainError):
    """Dados inválidos segundo regra de negócio (HTTP 422)."""


class PayloadTooLargeError(DomainError):
    """Arquivo ou carga acima do limite permitido (HTTP 413)."""


class AuthRequiredError(DomainError):
    """Sessão externa expirada ou não autenticada (HTTP 401)."""


class RateLimitedError(DomainError):
    """Limite de requisições de serviço externo atingido (HTTP 429)."""


class ExternalServiceError(DomainError):
    """Falha ao se comunicar com provedor externo (HTTP 502)."""


class ServiceUnavailableError(DomainError):
    """Recurso opcional não configurado, ex.: chave de IA ausente (HTTP 503)."""
