from io import BytesIO

from pypdf import PdfReader

from app.api.deps import get_tailor
from app.integrations.ai.tailor import ResumeEducation, ResumeExperience, ResumeProject, TailoredResume
from app.integrations.documents.pdf_builder import render_resume_pdf, safe_pdf_filename
from app.main import app

SAMPLE_TAILORED = TailoredResume(
    full_name="Ana Costa",
    headline="Engenheira de Software Python & FastAPI",
    contact_items=["Recife, PE", "ana@email.com", "(81) 99999-0000", "linkedin.com/in/anacosta"],
    summary="Desenvolvedora Python com 3 anos de prática em FastAPI, SQL e React para APIs <seguras> & escaláveis.",
    skills=["Python", "FastAPI", "SQL", "React", "Git"],
    experiences=[
        ResumeExperience(
            role="Desenvolvedora Back-end",
            company="Tech Recife",
            period="2023 - Atual",
            location="Recife, PE",
            bullets=[
                "Criou APIs REST em FastAPI e SQL que reduziram em 35% o tempo de resposta.",
                "Integrou front-end React com serviços Python em produção.",
            ],
        )
    ],
    projects=[
        ResumeProject(
            name="Radar de Vagas",
            description="Sistema próprio de análise ATS para currículos e vagas.",
            technologies=["Python", "FastAPI", "Next.js"],
        )
    ],
    education=[
        ResumeEducation(degree="Bacharelado em Ciência da Computação", institution="UFPE", period="2019 - 2023")
    ],
    languages=["Português (nativo)", "Inglês (intermediário)"],
    certifications=["AWS Cloud Practitioner"],
)


class FakeTailor:
    def tailor(self, **kwargs) -> TailoredResume:
        return SAMPLE_TAILORED.model_copy(deep=True)


def test_render_resume_pdf_gera_pdf_legivel_para_ats():
    pdf_bytes = render_resume_pdf(SAMPLE_TAILORED)
    assert pdf_bytes.startswith(b"%PDF-")

    reader = PdfReader(BytesIO(pdf_bytes))
    extracted = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert "Ana Costa" in extracted
    assert "FastAPI" in extracted
    assert "Tech Recife" in extracted
    assert "35%" in extracted
    assert "UFPE" in extracted


def test_safe_pdf_filename_remove_acentos_e_simbolos():
    assert safe_pdf_filename("SENAI/PE — Cód. 310 Pesquisador Assistente II") == (
        "curriculo-senai-pe-cod-310-pesquisador-assistente-ii.pdf"
    )


def test_tailored_pdf_endpoint_retorna_arquivo_pdf(client):
    resume = client.post(
        "/resumes/text",
        json={"name": "Dev Python", "text": "Ana Costa\nana@email.com\nExperiência com Python, FastAPI e SQL."},
    ).json()
    job = client.post(
        "/jobs/manual",
        json={
            "title": "Engenheira de Software Python",
            "company": "Acme",
            "description": "Buscamos pessoa desenvolvedora Python com FastAPI, bancos SQL e boas práticas de API.",
        },
    ).json()["job"]

    app.dependency_overrides[get_tailor] = lambda: FakeTailor()
    try:
        response = client.post(f"/jobs/{job['id']}/tailored-pdf", params={"resume_id": resume["id"]})
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert "curriculo-engenheira-de-software-python.pdf" in response.headers["content-disposition"]
    assert response.content.startswith(b"%PDF-")


def test_tailored_pdf_usa_resumo_personalizado(client):
    resume = client.post(
        "/resumes/text",
        json={
            "name": "Dev Python",
            "text": "Ana Costa\nana@email.com\nDesenvolvedora Python com experiência em FastAPI e SQL.",
        },
    ).json()
    job = client.post(
        "/jobs/manual",
        json={
            "title": "Engenheira de Software Python",
            "description": "Buscamos pessoa desenvolvedora Python com FastAPI, bancos SQL e testes automatizados.",
        },
    ).json()["job"]

    custom = "Engenheira de Software com foco em Python, FastAPI e sistemas de alta confiabilidade."
    app.dependency_overrides[get_tailor] = lambda: FakeTailor()
    try:
        response = client.post(
            f"/jobs/{job['id']}/tailored-pdf",
            params={"resume_id": resume["id"]},
            json={"custom_summary": custom},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    extracted = "\n".join(page.extract_text() or "" for page in PdfReader(BytesIO(response.content)).pages)
    assert "alta confiabilidade" in extracted


def test_tailored_pdf_sem_chave_retorna_503(client, monkeypatch):
    resume = client.post(
        "/resumes/text",
        json={
            "name": "Dev Python",
            "text": "Ana Costa\nana@email.com\nDesenvolvedora Python com experiência em FastAPI, SQL e testes.",
        },
    ).json()
    job = client.post(
        "/jobs/manual",
        json={
            "title": "Dev Python",
            "description": "Vaga para desenvolvimento back-end em Python, FastAPI, SQL e testes automatizados.",
        },
    ).json()["job"]

    monkeypatch.setenv("AI_PROVIDER", "gemini")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    response = client.post(f"/jobs/{job['id']}/tailored-pdf", params={"resume_id": resume["id"]})
    assert response.status_code == 503
    assert "GEMINI_API_KEY" in response.json()["detail"]
