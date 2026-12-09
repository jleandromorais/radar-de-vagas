"""Revisão crítica de currículo x vaga com IA, com provedor trocável.

O provedor é escolhido por variável de ambiente (`AI_PROVIDER`, padrão `gemini`).
Sem chave configurada, o resto do sistema continua funcionando normalmente.
"""
from __future__ import annotations

import json
import os
from typing import Any, Protocol

import httpx
from pydantic import BaseModel, Field, ValidationError

DEFAULT_PROVIDER = "gemini"
DEFAULT_GEMINI_MODEL = "gemini-4-hydrogen"
FALLBACK_GEMINI_MODELS: tuple[str, ...] = ("gemini-3.5-flash-lite", "gemini-3.1-flash-lite")
TRANSIENT_STATUS_CODES = {500, 502, 503, 504}
GEMINI_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
REQUEST_TIMEOUT_SECONDS = 60.0
MAX_TEXT_CHARS = 16_000

SYSTEM_PROMPT = """Você é uma pessoa recrutadora técnica sênior e especialista em ATS no Brasil.
Avalie a aderência real entre a vaga e o currículo do candidato e dê recomendações práticas em português do Brasil.

Regras obrigatórias:
1. NUNCA invente experiências, habilidades, empresas, cursos, datas ou números que não existam no currículo.
2. Só reorganize, destaque ou reformule o que já está no currículo. Quando faltar um requisito real,
   aponte como lacuna honesta em `weaknesses` ou sugira como lidar com isso sem mentir.
3. Seja direto, específico e útil: cite termos reais da vaga e trechos reais do currículo.
4. No campo `rewritten_summary`, escreva um resumo profissional curto, natural e confiante (2 a 3 frases,
   entre 40 e 65 palavras, cerca de 3 linhas), usando apenas fatos reais do currículo:
   - Mantenha consistência de pessoa verbal (prefira estilo direto/impessoal, sem misturar 1ª e 3ª pessoa).
   - NUNCA use frases artificiais como "alinhado ao cargo de...", "buscando a vaga de...", códigos internos da vaga
     (ex.: "Cód. 310") ou expressões que diminuem o candidato (ex.: "quase 1 ano de experiência").
   - Não transforme o resumo num bloco longo repetindo todas as experiências, monitorias ou datas de formatura;
     foque em: perfil/stack principal + 1 grande resultado real ligado à vaga.
5. Em `edits`, liste de 2 a 5 ajustes concretos por seção (ex.: Resumo, Experiência, Habilidades,
   Projetos, Formação), sempre com um exemplo reescrito fiel ao currículo."""

RESPONSE_SCHEMA: dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "score": {"type": "INTEGER", "description": "Nota de 0 a 100 para a aderência geral do currículo à vaga."},
        "verdict": {
            "type": "STRING",
            "description": "Veredito curto em até 6 palavras (ex.: Forte aderência com pequenos ajustes).",
        },
        "summary": {
            "type": "STRING",
            "description": "Justificativa objetiva da avaliação em 2 a 3 frases.",
        },
        "strengths": {
            "type": "ARRAY",
            "items": {"type": "STRING"},
            "description": "3 a 5 pontos fortes concretos do currículo para esta vaga.",
        },
        "weaknesses": {
            "type": "ARRAY",
            "items": {"type": "STRING"},
            "description": "2 a 5 lacunas ou pontos fracos honestos frente à vaga.",
        },
        "edits": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "section": {"type": "STRING", "description": "Nome da seção do currículo."},
                    "reason": {"type": "STRING", "description": "Por que esse ajuste importa para a vaga."},
                    "example": {"type": "STRING", "description": "Exemplo reescrito sem inventar experiência."},
                },
                "required": ["section", "reason", "example"],
            },
            "description": "2 a 5 sugestões práticas de edição por seção com exemplo reescrito.",
        },
        "rewritten_summary": {
            "type": "STRING",
            "description": (
                "Resumo profissional curto e natural (2 a 3 frases, 40 a 65 palavras), sem frases robóticas "
                "nem inventar fatos."
            ),
        },
    },
    "required": ["score", "verdict", "summary", "strengths", "weaknesses", "edits", "rewritten_summary"],
}


class AIReviewError(RuntimeError):
    """Falha ao gerar a revisão com IA."""


class AIReviewNotConfigured(AIReviewError):
    """Chave de API do provedor de IA não configurada."""


class AIReviewRateLimit(AIReviewError):
    """Limite de requisições do provedor de IA atingido."""


class AIReviewEdit(BaseModel):
    section: str
    reason: str
    example: str


class AIReviewResult(BaseModel):
    score: int = Field(ge=0, le=100)
    verdict: str
    summary: str
    strengths: list[str]
    weaknesses: list[str]
    edits: list[AIReviewEdit]
    rewritten_summary: str
    provider: str
    model: str


class AIReviewer(Protocol):
    """Interface única para provedores de revisão com IA (Gemini, Claude, etc.)."""

    def review(
        self,
        *,
        job_title: str,
        job_company: str | None,
        job_description: str,
        resume_text: str,
        ats_details: dict[str, Any],
    ) -> AIReviewResult: ...


def build_user_prompt(
    *,
    job_title: str,
    job_company: str | None,
    job_description: str,
    resume_text: str,
    ats_details: dict[str, Any],
) -> str:
    skills = ats_details.get("skills") or {}
    matched = [s["name"] for s in skills.get("matched", []) if isinstance(s, dict) and s.get("name")]
    missing = [s["name"] for s in skills.get("missing", []) if isinstance(s, dict) and s.get("name")]
    ats_score = ats_details.get("score")

    company_line = f"Empresa: {job_company}\n" if job_company else ""
    ats_lines = [f"Nota ATS local: {ats_score}/100"] if ats_score is not None else []
    if matched:
        ats_lines.append(f"Habilidades encontradas pelo ATS: {', '.join(matched)}")
    if missing:
        ats_lines.append(f"Habilidades ausentes segundo o ATS: {', '.join(missing)}")

    ats_block = "\n".join(ats_lines)
    return (
        f"=== VAGA ===\n"
        f"Cargo: {job_title}\n"
        f"{company_line}"
        f"Descrição:\n{job_description[:MAX_TEXT_CHARS]}\n\n"
        f"=== CURRÍCULO ===\n"
        f"{resume_text[:MAX_TEXT_CHARS]}\n\n"
        f"=== CONTEXTO DO ATS LOCAL ===\n"
        f"{ats_block or 'Sem resumo ATS.'}"
    )


def _extract_gemini_text(payload: dict[str, Any]) -> str:
    candidates = payload.get("candidates") or []
    if not candidates:
        raise AIReviewError("O Gemini não retornou conteúdo para esta análise. Tente novamente.")
    parts = (candidates[0].get("content") or {}).get("parts") or []
    text = "".join(part.get("text", "") for part in parts if isinstance(part, dict)).strip()
    if not text:
        raise AIReviewError("A resposta do Gemini veio vazia. Tente novamente.")
    return text


def _parse_review_json(raw_text: str, *, provider: str, model: str) -> AIReviewResult:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise AIReviewError("O Gemini devolveu uma resposta fora do formato esperado. Tente novamente.") from exc
    if not isinstance(data, dict):
        raise AIReviewError("O Gemini devolveu uma resposta fora do formato esperado. Tente novamente.")

    if isinstance(data.get("score"), (int, float)):
        data["score"] = max(0, min(100, round(data["score"])))
    data["provider"] = provider
    data["model"] = model
    try:
        return AIReviewResult.model_validate(data)
    except ValidationError as exc:
        raise AIReviewError("A revisão do Gemini veio incompleta. Tente novamente.") from exc


def call_gemini_json(
    *,
    api_key: str,
    model: str,
    body: dict[str, Any],
    timeout: float = REQUEST_TIMEOUT_SECONDS,
) -> tuple[str, str]:
    """Chama a API do Gemini com fallback automático para modelos reserva em erros transitórios (503/500)."""
    candidates = [model, *(m for m in FALLBACK_GEMINI_MODELS if m != model)]
    last_error: AIReviewError | None = None

    for index, candidate in enumerate(candidates):
        url = GEMINI_ENDPOINT.format(model=candidate)
        try:
            response = httpx.post(
                url,
                headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
                json=body,
                timeout=timeout,
            )
        except httpx.TimeoutException as exc:
            last_error = AIReviewError("A API do Gemini demorou demais para responder. Tente novamente.")
            if index + 1 < len(candidates):
                continue
            raise last_error from exc
        except httpx.HTTPError as exc:
            raise AIReviewError(f"Erro de conexão com a API do Gemini: {exc}") from exc

        if response.status_code == 429:
            raise AIReviewRateLimit(
                "Limite de requisições da API do Gemini atingido. Aguarde um pouco e tente de novo."
            )
        if response.status_code in {400, 401, 403}:
            raise AIReviewError(
                "Chave da API do Gemini inválida ou sem permissão. Confira GEMINI_API_KEY no arquivo backend/.env."
            )
        if response.status_code == 404:
            raise AIReviewError(
                f"Modelo Gemini '{candidate}' não encontrado. Confira GEMINI_MODEL no arquivo backend/.env."
            )
        if response.status_code in TRANSIENT_STATUS_CODES:
            last_error = AIReviewError(
                f"O servidor do Gemini está temporariamente instável (HTTP {response.status_code}). Tente novamente."
            )
            if index + 1 < len(candidates):
                continue
            raise last_error
        if response.status_code >= 400:
            raise AIReviewError(f"A API do Gemini retornou erro {response.status_code}. Tente novamente.")

        return _extract_gemini_text(response.json()), candidate

    raise last_error or AIReviewError("Não foi possível obter resposta da API do Gemini.")


class GeminiReviewer:
    """Revisor de currículo usando a API oficial do Google Gemini."""

    provider = "gemini"

    def __init__(self, api_key: str, model: str = DEFAULT_GEMINI_MODEL, timeout: float = REQUEST_TIMEOUT_SECONDS):
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    def review(
        self,
        *,
        job_title: str,
        job_company: str | None,
        job_description: str,
        resume_text: str,
        ats_details: dict[str, Any],
    ) -> AIReviewResult:
        prompt = build_user_prompt(
            job_title=job_title,
            job_company=job_company,
            job_description=job_description,
            resume_text=resume_text,
            ats_details=ats_details,
        )
        body = {
            "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.3,
                "responseMimeType": "application/json",
                "responseSchema": RESPONSE_SCHEMA,
            },
        }
        text, used_model = call_gemini_json(api_key=self.api_key, model=self.model, body=body, timeout=self.timeout)
        return _parse_review_json(text, provider=self.provider, model=used_model)


def get_ai_reviewer() -> AIReviewer:
    """Instancia o provedor configurado em AI_PROVIDER (padrão: gemini)."""
    provider = os.getenv("AI_PROVIDER", DEFAULT_PROVIDER).strip().lower() or DEFAULT_PROVIDER
    if provider == "gemini":
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key:
            raise AIReviewNotConfigured(
                "Revisão com IA não configurada: adicione GEMINI_API_KEY no arquivo backend/.env "
                "(chave gratuita em https://aistudio.google.com/apikey) e reinicie o back-end."
            )
        model = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
        return GeminiReviewer(api_key=api_key, model=model)
    raise AIReviewNotConfigured(f"Provedor de IA '{provider}' não suportado. Use AI_PROVIDER=gemini.")
