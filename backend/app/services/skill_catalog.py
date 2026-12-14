"""Catálogo dinâmico de habilidades no SQLite, com carga inicial de skills.py e descoberta a partir das vagas."""
from __future__ import annotations

import json
import os
from collections import defaultdict
from typing import Any, Protocol

from pydantic import BaseModel, Field, ValidationError
from sqlmodel import Session, select

from app.core.errors import ConflictError, InvalidInputError, NotFoundError
from app.domain.ats import SKILLS, contains_term, normalize
from app.integrations.ai import (
    DEFAULT_GEMINI_MODEL,
    DEFAULT_PROVIDER,
    REQUEST_TIMEOUT_SECONDS,
    AIReviewError,
    AIReviewNotConfigured,
    call_gemini_json,
)
from app.models import Analysis, DismissedTerm, Job, SkillEntry
from app.schemas import SkillCreate, SkillSuggestion, SkillUpdate

SKILL_CATEGORIES: tuple[str, ...] = (*SKILLS.keys(), "Outros")
MAX_AI_JOBS = 12
MAX_JOB_SNIPPET = 1_800

DISCOVER_SYSTEM_PROMPT = """Você é especialista em recrutamento técnico e sistemas ATS no Brasil.
Analise as descrições de vagas fornecidas e identifique habilidades técnicas, ferramentas, frameworks,
bibliotecas, plataformas, metodologias ou certificações REAIS que aparecem nas vagas e que AINDA NÃO
constam na lista de habilidades já cadastradas.

Regras obrigatórias:
1. Retorne apenas habilidades reais que aparecem explicitamente nas vagas fornecidas.
2. NUNCA repita habilidades que já estão na lista de cadastradas (nem como sinônimo).
3. Ignore palavras genéricas de anúncio (ex.: equipe, vaga, projeto, solução, sistema, cliente, suporte).
4. Para cada habilidade, escolha uma categoria da lista permitida e forneça sinônimos curtos em minúsculas
   e sem acento (incluindo o próprio nome normalizado)."""

DISCOVER_RESPONSE_SCHEMA: dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "skills": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "name": {
                        "type": "STRING",
                        "description": "Nome oficial da habilidade (ex.: Power Apps, n8n, dbt).",
                    },
                    "category": {
                        "type": "STRING",
                        "description": "Uma das categorias permitidas.",
                    },
                    "aliases": {
                        "type": "ARRAY",
                        "items": {"type": "STRING"},
                        "description": "Sinônimos em minúsculas e sem acento para busca no texto.",
                    },
                },
                "required": ["name", "category", "aliases"],
            },
        }
    },
    "required": ["skills"],
}


class DiscoveredSkillItem(BaseModel):
    name: str
    category: str = "Outros"
    aliases: list[str] = Field(default_factory=list)


class DiscoveredSkillsPayload(BaseModel):
    skills: list[DiscoveredSkillItem] = Field(default_factory=list)


class SkillDiscoverer(Protocol):
    """Interface trocável para descoberta de habilidades novas via IA."""

    def discover(
        self,
        *,
        jobs: list[tuple[str, str]],
        existing_skills: list[str],
        categories: tuple[str, ...],
        limit: int,
    ) -> list[DiscoveredSkillItem]: ...


class GeminiSkillDiscoverer:
    """Usa a API do Gemini para extrair habilidades técnicas ainda ausentes no catálogo."""

    def __init__(self, api_key: str, model: str = DEFAULT_GEMINI_MODEL, timeout: float = REQUEST_TIMEOUT_SECONDS):
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    def discover(
        self,
        *,
        jobs: list[tuple[str, str]],
        existing_skills: list[str],
        categories: tuple[str, ...],
        limit: int,
    ) -> list[DiscoveredSkillItem]:
        jobs_block = "\n\n".join(
            f"--- Vaga {idx + 1}: {title} ---\n{desc[:MAX_JOB_SNIPPET]}"
            for idx, (title, desc) in enumerate(jobs[:MAX_AI_JOBS])
        )
        prompt = (
            f"Categorias permitidas: {', '.join(categories)}\n"
            f"Limite máximo de sugestões: {limit}\n\n"
            f"=== HABILIDADES JÁ CADASTRADAS (NÃO REPETIR) ===\n"
            f"{', '.join(existing_skills)}\n\n"
            f"=== VAGAS ===\n"
            f"{jobs_block}"
        )
        body = {
            "systemInstruction": {"parts": [{"text": DISCOVER_SYSTEM_PROMPT}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.2,
                "responseMimeType": "application/json",
                "responseSchema": DISCOVER_RESPONSE_SCHEMA,
            },
        }
        raw, _ = call_gemini_json(api_key=self.api_key, model=self.model, body=body, timeout=self.timeout)
        return _parse_discovered_json(raw)


def _parse_discovered_json(raw_text: str) -> list[DiscoveredSkillItem]:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
    try:
        data = json.loads(cleaned)
        payload = DiscoveredSkillsPayload.model_validate(data)
    except (json.JSONDecodeError, ValidationError) as exc:
        raise AIReviewError("O Gemini devolveu as sugestões de habilidades fora do formato esperado.") from exc
    return payload.skills


def get_skill_discoverer() -> SkillDiscoverer:
    """Instancia o descobridor de skills configurado em AI_PROVIDER (padrão: gemini)."""
    provider = os.getenv("AI_PROVIDER", DEFAULT_PROVIDER).strip().lower() or DEFAULT_PROVIDER
    if provider == "gemini":
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key:
            raise AIReviewNotConfigured(
                "Descoberta com IA não configurada: adicione GEMINI_API_KEY no arquivo backend/.env."
            )
        model = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
        return GeminiSkillDiscoverer(api_key=api_key, model=model)
    raise AIReviewNotConfigured(f"Provedor de IA '{provider}' não suportado. Use AI_PROVIDER=gemini.")


# ---------- Helpers de normalização e seed ----------

def clean_aliases(name: str, aliases: list[str] | None) -> list[str]:
    """Normaliza sinônimos (minúsculas, sem acento, únicos) garantindo o próprio nome."""
    seen: list[str] = []
    candidates = [name, *(aliases or [])]
    for item in candidates:
        norm = normalize(item)
        if norm and norm not in seen:
            seen.append(norm)
    return seen


def clean_category(category: str | None) -> str:
    value = (category or "").strip()
    return value if value in SKILL_CATEGORIES else "Outros"


def ensure_skills_seeded(session: Session) -> None:
    """Popula a tabela SkillEntry com o dicionário base de skills.py caso esteja vazia."""
    if session.exec(select(SkillEntry.id)).first() is not None:
        return
    for category, group in SKILLS.items():
        for name, aliases in group.items():
            session.add(
                SkillEntry(
                    name=name,
                    category=category,
                    aliases=clean_aliases(name, aliases),
                    source="seed",
                )
            )
    session.commit()


def load_skill_catalog(session: Session) -> tuple[dict[str, list[str]], dict[str, str]]:
    """Devolve (skill_aliases, skill_category) a partir do banco, garantindo carga inicial."""
    ensure_skills_seeded(session)
    entries = session.exec(select(SkillEntry)).all()
    aliases = {entry.name: (entry.aliases or clean_aliases(entry.name, [])) for entry in entries}
    categories = {entry.name: entry.category for entry in entries}
    return aliases, categories


# ---------- CRUD ----------

def list_skills(session: Session) -> list[SkillEntry]:
    ensure_skills_seeded(session)
    entries = session.exec(select(SkillEntry)).all()
    order = {cat: idx for idx, cat in enumerate(SKILL_CATEGORIES)}
    return sorted(entries, key=lambda item: (order.get(item.category, 99), item.name.lower()))


def _find_duplicate(session: Session, name: str, exclude_id: int | None = None) -> SkillEntry | None:
    target = normalize(name)
    for entry in session.exec(select(SkillEntry)).all():
        if exclude_id is not None and entry.id == exclude_id:
            continue
        if normalize(entry.name) == target:
            return entry
    return None


def create_skill(session: Session, body: SkillCreate) -> SkillEntry:
    ensure_skills_seeded(session)
    name = body.name.strip()
    if not name:
        raise InvalidInputError("Informe o nome da habilidade.")
    if _find_duplicate(session, name):
        raise ConflictError(f'A habilidade "{name}" já está cadastrada no catálogo.')

    aliases = clean_aliases(name, body.aliases)
    entry = SkillEntry(
        name=name,
        category=clean_category(body.category),
        aliases=aliases,
        source=body.source,
    )
    session.add(entry)
    # Se algum alias estava ignorado, remove da lista de ignorados.
    for alias in aliases:
        dismissed = session.exec(select(DismissedTerm).where(DismissedTerm.term == alias)).first()
        if dismissed:
            session.delete(dismissed)
    session.commit()
    session.refresh(entry)
    return entry


def update_skill(session: Session, skill_id: int, body: SkillUpdate) -> SkillEntry:
    ensure_skills_seeded(session)
    entry = session.get(SkillEntry, skill_id)
    if entry is None:
        raise NotFoundError("Habilidade não encontrada.")

    if body.name is not None:
        new_name = body.name.strip()
        if not new_name:
            raise InvalidInputError("O nome da habilidade não pode ficar vazio.")
        if _find_duplicate(session, new_name, exclude_id=skill_id):
            raise ConflictError(f'Já existe outra habilidade chamada "{new_name}".')
        entry.name = new_name

    if body.category is not None:
        entry.category = clean_category(body.category)

    if body.aliases is not None:
        entry.aliases = clean_aliases(entry.name, body.aliases)
    elif body.name is not None:
        entry.aliases = clean_aliases(entry.name, entry.aliases)

    session.add(entry)
    session.commit()
    session.refresh(entry)
    return entry


def delete_skill(session: Session, skill_id: int) -> None:
    ensure_skills_seeded(session)
    entry = session.get(SkillEntry, skill_id)
    if entry is None:
        raise NotFoundError("Habilidade não encontrada.")
    session.delete(entry)
    session.commit()


def dismiss_term(session: Session, term: str) -> None:
    norm = normalize(term)
    if not norm:
        raise InvalidInputError("Termo inválido.")
    existing = session.exec(select(DismissedTerm).where(DismissedTerm.term == norm)).first()
    if existing is None:
        session.add(DismissedTerm(term=norm))
        session.commit()


# ---------- Descoberta automática de novas skills ----------

def _format_suggested_name(term: str) -> str:
    if len(term) <= 4 and term.isalpha():
        return term.upper()
    return " ".join(part.capitalize() for part in term.split())


def suggest_skills_from_jobs(
    session: Session,
    *,
    job_id: int | None = None,
    limit: int = 20,
) -> list[SkillSuggestion]:
    """Extrai termos frequentes das vagas salvas que ainda não existem no catálogo de skills."""
    aliases_map, _ = load_skill_catalog(session)
    known_aliases = {alias for aliases in aliases_map.values() for alias in aliases}
    dismissed = set(session.exec(select(DismissedTerm.term)).all())

    jobs_query = select(Job)
    if job_id is not None:
        jobs_query = jobs_query.where(Job.id == job_id)
    jobs = {job.id: job for job in session.exec(jobs_query).all() if job.id is not None}
    if not jobs:
        return []

    analyses_query = select(Analysis)
    if job_id is not None:
        analyses_query = analyses_query.where(Analysis.job_id == job_id)

    # Uma lista única de keywords por vaga (as keywords dependem só da vaga, não do currículo).
    terms_by_job: dict[int, set[str]] = defaultdict(set)
    for analysis in session.exec(analyses_query).all():
        if analysis.job_id not in jobs:
            continue
        kw = (analysis.details or {}).get("keywords") or {}
        for term in (*(kw.get("matched") or []), *(kw.get("missing") or [])):
            norm = normalize(str(term))
            if norm and norm not in known_aliases and norm not in dismissed:
                terms_by_job[analysis.job_id].add(norm)

    term_jobs: dict[str, list[str]] = defaultdict(list)
    for jid, terms in terms_by_job.items():
        title = jobs[jid].title
        for term in terms:
            term_jobs[term].append(title)

    ranked = sorted(term_jobs.items(), key=lambda item: (-len(item[1]), item[0]))
    return [
        SkillSuggestion(
            term=term,
            suggested_name=_format_suggested_name(term),
            category="Outros",
            aliases=[term],
            jobs_count=len(titles),
            sample_jobs=titles[:3],
            source="ats",
        )
        for term, titles in ranked[:limit]
    ]


def discover_skills_with_ai(
    session: Session,
    *,
    discoverer: SkillDiscoverer,
    job_id: int | None = None,
    limit: int = 12,
) -> list[SkillSuggestion]:
    """Usa IA para identificar habilidades técnicas nas vagas que ainda não estão no catálogo."""
    aliases_map, _ = load_skill_catalog(session)
    known_aliases = {alias for aliases in aliases_map.values() for alias in aliases}
    dismissed = set(session.exec(select(DismissedTerm.term)).all())

    query = select(Job).order_by(Job.created_at.desc())
    if job_id is not None:
        query = query.where(Job.id == job_id)
    jobs = list(session.exec(query).all())[:MAX_AI_JOBS]
    if not jobs:
        return []

    raw_items = discoverer.discover(
        jobs=[(job.title, job.description) for job in jobs],
        existing_skills=sorted(aliases_map.keys()),
        categories=SKILL_CATEGORIES,
        limit=limit,
    )

    norm_jobs = [(job.title, normalize(f"{job.title} {job.description}")) for job in jobs]
    suggestions: list[SkillSuggestion] = []
    seen_terms: set[str] = set()

    for item in raw_items:
        name = item.name.strip()
        aliases = clean_aliases(name, item.aliases)
        if not name or not aliases:
            continue
        primary = aliases[0]
        if primary in seen_terms or primary in dismissed or any(a in known_aliases for a in aliases):
            continue
        seen_terms.add(primary)

        matched_titles = [
            title for title, norm_text in norm_jobs if any(contains_term(norm_text, a) for a in aliases)
        ]
        suggestions.append(
            SkillSuggestion(
                term=primary,
                suggested_name=name,
                category=clean_category(item.category),
                aliases=aliases,
                jobs_count=len(matched_titles) or 1,
                sample_jobs=(matched_titles or [jobs[0].title])[:3],
                source="ai",
            )
        )
        if len(suggestions) >= limit:
            break

    suggestions.sort(key=lambda s: (-s.jobs_count, s.suggested_name.lower()))
    return suggestions
