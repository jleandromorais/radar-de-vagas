"""Gera uma versão estruturada do currículo adaptada à vaga usando IA (sem inventar fatos)."""
from __future__ import annotations

import json
import os
from typing import Any, Protocol

from pydantic import BaseModel, Field, ValidationError

from app.integrations.ai.reviewer import (
    DEFAULT_GEMINI_MODEL,
    DEFAULT_PROVIDER,
    MAX_TEXT_CHARS,
    REQUEST_TIMEOUT_SECONDS,
    AIReviewError,
    AIReviewNotConfigured,
    call_gemini_json,
)

TAILOR_SYSTEM_PROMPT = """Você é um especialista sênior em currículos e sistemas ATS no Brasil.
Sua tarefa é reestruturar e adaptar o currículo ORIGINAL do candidato especificamente para a VAGA informada,
devolvendo um currículo completo, claro, objetivo e pronto para virar PDF em português do Brasil.

Regras obrigatórias e inegociáveis:
1. NUNCA invente experiências, empresas, cargos, datas, cursos, certificações, projetos, números ou habilidades
   que não existam no currículo original.
2. Preserve fielmente o nome completo, dados de contato reais (e-mail, telefone, LinkedIn, GitHub, cidade/UF),
   empresas, cargos, períodos e formação do currículo original.
3. Adapte o `headline` (título curto e limpo logo abaixo do nome, sem códigos internos da vaga), o `summary`,
   a ordem das `skills` e a redação dos bullets de `experiences` e `projects` para destacar o que o candidato
   JÁ fez que mais conversa com a vaga, usando o vocabulário natural da vaga.
4. Regras estritas para o `summary` (Resumo Profissional):
   - Máximo de 2 a 3 frases curtas (40 a 65 palavras no total — 3 a 4 linhas no PDF).
   - Tom natural, confiante e impessoal de currículo humano (sem misturar 1ª e 3ª pessoa).
   - NUNCA escreva frases robóticas como "alinhado ao cargo de...", "interessado na vaga de...", códigos internos
     da vaga (ex.: "Cód. 310") ou frases que diminuem o perfil (ex.: "com quase 1 ano de experiência").
   - Não despeje todo o currículo no resumo (deixe detalhes de projetos, monitoria e formatura nas seções próprias);
     destaque apenas o perfil/stack principal e 1 entrega real de alto impacto.
5. Mantenha bullets concisos, orientados a ação e impacto real (preservando os números originais sem inventar novos).
6. Se uma seção (ex.: `projects`, `languages`, `certifications`) não existir no currículo original,
   retorne lista vazia."""

TAILORED_RESUME_SCHEMA: dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "full_name": {"type": "STRING", "description": "Nome completo do candidato."},
        "headline": {"type": "STRING", "description": "Título profissional curto alinhado à vaga e fiel ao perfil."},
        "contact_items": {
            "type": "ARRAY",
            "items": {"type": "STRING"},
            "description": "Itens reais de contato do currículo (cidade, telefone, e-mail, LinkedIn, GitHub).",
        },
        "summary": {
            "type": "STRING",
            "description": (
                "Resumo profissional curto e natural (2 a 3 frases, 40 a 65 palavras), sem frases robóticas "
                "nem repetir todo o currículo."
            ),
        },
        "skills": {
            "type": "ARRAY",
            "items": {"type": "STRING"},
            "description": "Habilidades reais do candidato ordenadas com as mais relevantes para a vaga primeiro.",
        },
        "experiences": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "role": {"type": "STRING"},
                    "company": {"type": "STRING"},
                    "period": {"type": "STRING"},
                    "location": {"type": "STRING"},
                    "bullets": {"type": "ARRAY", "items": {"type": "STRING"}},
                },
                "required": ["role", "company", "period", "bullets"],
            },
        },
        "projects": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "name": {"type": "STRING"},
                    "description": {"type": "STRING"},
                    "technologies": {"type": "ARRAY", "items": {"type": "STRING"}},
                },
                "required": ["name", "description"],
            },
        },
        "education": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "degree": {"type": "STRING"},
                    "institution": {"type": "STRING"},
                    "period": {"type": "STRING"},
                },
                "required": ["degree", "institution", "period"],
            },
        },
        "languages": {"type": "ARRAY", "items": {"type": "STRING"}},
        "certifications": {"type": "ARRAY", "items": {"type": "STRING"}},
    },
    "required": [
        "full_name",
        "headline",
        "contact_items",
        "summary",
        "skills",
        "experiences",
        "projects",
        "education",
        "languages",
        "certifications",
    ],
}


class ResumeExperience(BaseModel):
    role: str
    company: str
    period: str
    location: str = ""
    bullets: list[str] = Field(default_factory=list)


class ResumeProject(BaseModel):
    name: str
    description: str
    technologies: list[str] = Field(default_factory=list)


class ResumeEducation(BaseModel):
    degree: str
    institution: str
    period: str


class TailoredResume(BaseModel):
    full_name: str
    headline: str
    contact_items: list[str] = Field(default_factory=list)
    summary: str
    skills: list[str] = Field(default_factory=list)
    experiences: list[ResumeExperience] = Field(default_factory=list)
    projects: list[ResumeProject] = Field(default_factory=list)
    education: list[ResumeEducation] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)


class ResumeTailor(Protocol):
    """Interface única para adaptar um currículo à vaga antes de gerar o PDF."""

    def tailor(
        self,
        *,
        job_title: str,
        job_company: str | None,
        job_description: str,
        resume_text: str,
        ats_details: dict[str, Any],
        ai_review: dict[str, Any] | None = None,
    ) -> TailoredResume: ...


def build_tailor_prompt(
    *,
    job_title: str,
    job_company: str | None,
    job_description: str,
    resume_text: str,
    ats_details: dict[str, Any],
    ai_review: dict[str, Any] | None = None,
) -> str:
    company_line = f"Empresa: {job_company}\n" if job_company else ""
    suggestions = [
        f"- [{s.get('section', '')}] {s.get('message', '')}"
        for s in (ats_details.get("suggestions") or [])
        if isinstance(s, dict) and s.get("message")
    ]
    ai_lines: list[str] = []
    if isinstance(ai_review, dict):
        for edit in ai_review.get("edits") or []:
            if isinstance(edit, dict) and edit.get("section"):
                ai_lines.append(f"- [{edit['section']}] {edit.get('reason', '')} -> {edit.get('example', '')}")

    parts = [
        "=== VAGA ALVO ===",
        f"Cargo: {job_title}",
        f"{company_line}Descrição:\n{job_description[:MAX_TEXT_CHARS]}",
        "",
        "=== CURRÍCULO ORIGINAL (ÚNICA FONTE DE FATOS) ===",
        resume_text[:MAX_TEXT_CHARS],
    ]
    if suggestions:
        parts.extend(["", "=== SUGESTÕES DO ATS LOCAL ===", "\n".join(suggestions)])
    if ai_lines:
        parts.extend(["", "=== REVISÃO DE IA ANTERIOR ===", "\n".join(ai_lines)])
    return "\n".join(parts)


def _parse_tailored_json(raw_text: str) -> TailoredResume:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise AIReviewError("O Gemini devolveu o currículo fora do formato esperado. Tente novamente.") from exc
    try:
        return TailoredResume.model_validate(data)
    except ValidationError as exc:
        raise AIReviewError("O currículo adaptado veio incompleto. Tente novamente.") from exc


class GeminiResumeTailor:
    """Adapta o currículo para a vaga usando a API oficial do Google Gemini."""

    def __init__(self, api_key: str, model: str = DEFAULT_GEMINI_MODEL, timeout: float = REQUEST_TIMEOUT_SECONDS):
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    def tailor(
        self,
        *,
        job_title: str,
        job_company: str | None,
        job_description: str,
        resume_text: str,
        ats_details: dict[str, Any],
        ai_review: dict[str, Any] | None = None,
    ) -> TailoredResume:
        prompt = build_tailor_prompt(
            job_title=job_title,
            job_company=job_company,
            job_description=job_description,
            resume_text=resume_text,
            ats_details=ats_details,
            ai_review=ai_review,
        )
        body = {
            "systemInstruction": {"parts": [{"text": TAILOR_SYSTEM_PROMPT}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.25,
                "responseMimeType": "application/json",
                "responseSchema": TAILORED_RESUME_SCHEMA,
            },
        }
        text, _ = call_gemini_json(api_key=self.api_key, model=self.model, body=body, timeout=self.timeout)
        return _parse_tailored_json(text)


def get_resume_tailor() -> ResumeTailor:
    """Instancia o adaptador de currículo configurado em AI_PROVIDER (padrão: gemini)."""
    provider = os.getenv("AI_PROVIDER", DEFAULT_PROVIDER).strip().lower() or DEFAULT_PROVIDER
    if provider == "gemini":
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key:
            raise AIReviewNotConfigured(
                "Geração de currículo com IA não configurada: adicione GEMINI_API_KEY no arquivo backend/.env."
            )
        model = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
        return GeminiResumeTailor(api_key=api_key, model=model)
    raise AIReviewNotConfigured(f"Provedor de IA '{provider}' não suportado. Use AI_PROVIDER=gemini.")
