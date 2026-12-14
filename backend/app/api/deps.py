"""Dependências injetáveis da camada HTTP (FastAPI Depends)."""
from __future__ import annotations

from app.core.database import get_session
from app.integrations.ai import AIReviewer, ResumeTailor, get_ai_reviewer, get_resume_tailor
from app.integrations.jobs import LinkedInBrowserClient, LinkedInClient, MultiSourceJobClient, session
from app.services.skill_catalog import SkillDiscoverer, get_skill_discoverer


def get_linkedin_client() -> LinkedInClient | LinkedInBrowserClient:
    """Com a conta conectada, busca logado no Chrome; senão, usa as páginas públicas."""
    return LinkedInBrowserClient() if session.status == "conectado" else LinkedInClient()


def get_multi_source_client() -> MultiSourceJobClient:
    """Cliente de busca para portais abertos além do LinkedIn (injetável nos testes)."""
    return MultiSourceJobClient()


def get_reviewer() -> AIReviewer:
    """Provedor de revisão com IA (trocável via AI_PROVIDER / injetável nos testes)."""
    return get_ai_reviewer()


def get_tailor() -> ResumeTailor:
    """Adaptador de currículo com IA (trocável via AI_PROVIDER / injetável nos testes)."""
    return get_resume_tailor()


def get_discoverer() -> SkillDiscoverer:
    """Provedor de descoberta de skills com IA (injetável nos testes)."""
    return get_skill_discoverer()


__all__ = [
    "get_discoverer",
    "get_linkedin_client",
    "get_multi_source_client",
    "get_reviewer",
    "get_session",
    "get_tailor",
]
