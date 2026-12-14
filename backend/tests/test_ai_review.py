import json

import httpx
import pytest

from app.api.deps import get_reviewer
from app.integrations.ai.reviewer import (
    AIReviewEdit,
    AIReviewError,
    AIReviewNotConfigured,
    AIReviewRateLimit,
    AIReviewResult,
    GeminiReviewer,
    get_ai_reviewer,
)
from app.main import app

SAMPLE_RESUME = (
    "Ana Costa\nana@email.com | (81) 99999-0000\n"
    "Resumo: Desenvolvedora Python com 3 anos em FastAPI, SQL e React.\n"
    "Experiência: Criei APIs REST em FastAPI que reduziram 35% o tempo de resposta.\n"
    "Habilidades: Python, FastAPI, SQL, React, Git.\n"
)

SAMPLE_JOB = (
    "Buscamos pessoa desenvolvedora Python com experiência em FastAPI, bancos SQL, Docker e testes automatizados "
    "para atuar no desenvolvimento de APIs e microsserviços."
)

FAKE_REVIEW = AIReviewResult(
    score=78,
    verdict="Boa aderência com pequenos ajustes",
    summary="O currículo comprova prática em Python, FastAPI e SQL com resultados quantificados.",
    strengths=["Experiência prática em FastAPI e SQL", "Resultado mensurável (-35% no tempo de resposta)"],
    weaknesses=["Docker não aparece no currículo", "Testes automatizados não estão explícitos"],
    edits=[
        AIReviewEdit(
            section="Experiência",
            reason="Destacar os testes já praticados sem inventar ferramentas.",
            example="Desenvolvimento de APIs REST em Python/FastAPI com validação e cobertura de testes.",
        )
    ],
    rewritten_summary="Desenvolvedora Python com 3 anos em FastAPI, SQL e React, com foco em APIs REST escaláveis.",
    provider="gemini",
    model="gemini-4-hydrogen",
)


class FakeReviewer:
    def __init__(self, result: AIReviewResult = FAKE_REVIEW, error: Exception | None = None):
        self.result = result
        self.error = error
        self.calls = 0

    def review(self, **kwargs) -> AIReviewResult:
        self.calls += 1
        if self.error is not None:
            raise self.error
        return self.result


def _seed_job_and_resume(client) -> tuple[int, int]:
    resume = client.post("/resumes/text", json={"name": "Dev Python", "text": SAMPLE_RESUME}).json()
    job = client.post(
        "/jobs/manual",
        json={"title": "Dev Python Pleno", "company": "Acme", "description": SAMPLE_JOB},
    ).json()["job"]
    return job["id"], resume["id"]


def test_ai_review_salva_e_reaproveita_cache(client):
    job_id, resume_id = _seed_job_and_resume(client)
    fake = FakeReviewer()
    app.dependency_overrides[get_reviewer] = lambda: fake
    try:
        first = client.post(f"/jobs/{job_id}/ai-review", params={"resume_id": resume_id})
        second = client.post(f"/jobs/{job_id}/ai-review", params={"resume_id": resume_id})
        forced = client.post(f"/jobs/{job_id}/ai-review", params={"resume_id": resume_id, "force": True})
    finally:
        app.dependency_overrides.clear()

    assert first.status_code == 200
    body = first.json()
    assert body["ai_review"]["score"] == 78
    assert body["ai_review"]["provider"] == "gemini"
    assert second.status_code == 200
    assert forced.status_code == 200
    assert fake.calls == 2  # 1ª gerou, 2ª usou cache, 3ª forçou nova chamada

    detail = client.get(f"/jobs/{job_id}").json()
    assert detail["analyses"][0]["ai_review"]["verdict"] == FAKE_REVIEW.verdict


def test_ai_review_sem_chave_retorna_503(client, monkeypatch):
    job_id, resume_id = _seed_job_and_resume(client)
    monkeypatch.setenv("AI_PROVIDER", "gemini")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    response = client.post(f"/jobs/{job_id}/ai-review", params={"resume_id": resume_id})
    assert response.status_code == 503
    assert "GEMINI_API_KEY" in response.json()["detail"]


def test_ai_review_rate_limit_vira_429(client):
    job_id, resume_id = _seed_job_and_resume(client)
    app.dependency_overrides[get_reviewer] = lambda: FakeReviewer(error=AIReviewRateLimit("Limite atingido."))
    try:
        response = client.post(f"/jobs/{job_id}/ai-review", params={"resume_id": resume_id})
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 429


def test_gemini_reviewer_interpreta_resposta_da_api(monkeypatch):
    payload_json = {
        "score": 84,
        "verdict": "Excelente encaixe",
        "summary": "Currículo bem alinhado à vaga.",
        "strengths": ["FastAPI e SQL comprovados"],
        "weaknesses": ["Sem menção a Docker"],
        "edits": [{"section": "Resumo", "reason": "Focar no cargo", "example": "Desenvolvedora Python..."}],
        "rewritten_summary": "Desenvolvedora Python com experiência em FastAPI e SQL.",
    }

    def fake_post(url, headers, **kwargs):
        assert headers["x-goog-api-key"] == "fake-key"
        assert "gemini-4-hydrogen" in url
        assert "contents" in kwargs["json"]
        return httpx.Response(
            200,
            json={"candidates": [{"content": {"parts": [{"text": json.dumps(payload_json)}]}}]},
        )

    monkeypatch.setattr(httpx, "post", fake_post)
    result = GeminiReviewer(api_key="fake-key").review(
        job_title="Dev Python",
        job_company="Acme",
        job_description=SAMPLE_JOB,
        resume_text=SAMPLE_RESUME,
        ats_details={"score": 72},
    )
    assert result.score == 84
    assert result.provider == "gemini"
    assert result.model == "gemini-4-hydrogen"
    assert len(result.edits) == 1


def test_gemini_reviewer_chave_invalida_lanca_erro(monkeypatch):
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: httpx.Response(403, json={"error": "forbidden"}))
    with pytest.raises(AIReviewError, match="GEMINI_API_KEY"):
        GeminiReviewer(api_key="bad").review(
            job_title="Dev",
            job_company=None,
            job_description=SAMPLE_JOB,
            resume_text=SAMPLE_RESUME,
            ats_details={},
        )


def test_get_ai_reviewer_provedor_invalido(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "desconhecido")
    with pytest.raises(AIReviewNotConfigured):
        get_ai_reviewer()


def test_gemini_reviewer_usa_modelo_reserva_em_503(monkeypatch):
    payload_json = {
        "score": 81,
        "verdict": "Boa aderência",
        "summary": "Fallback funcionou.",
        "strengths": ["Python"],
        "weaknesses": ["Docker"],
        "edits": [{"section": "Resumo", "reason": "Clareza", "example": "Dev Python."}],
        "rewritten_summary": "Desenvolvedor Python com foco em APIs.",
    }
    called_urls: list[str] = []

    def fake_post(url, headers, **kwargs):
        called_urls.append(url)
        if "gemini-4-hydrogen" in url:
            return httpx.Response(503, json={"error": "unavailable"})
        return httpx.Response(
            200,
            json={"candidates": [{"content": {"parts": [{"text": json.dumps(payload_json)}]}}]},
        )

    monkeypatch.setattr(httpx, "post", fake_post)
    result = GeminiReviewer(api_key="fake-key").review(
        job_title="Dev Python",
        job_company="Acme",
        job_description=SAMPLE_JOB,
        resume_text=SAMPLE_RESUME,
        ats_details={},
    )
    assert len(called_urls) == 2
    assert result.model == "gemini-3.5-flash-lite"
    assert result.score == 81
