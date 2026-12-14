import json
from datetime import date

from app.api.deps import get_multi_source_client
from app.integrations.jobs.sources import (
    ExternalJob,
    JobSourceError,
    _matches_location,
    _matches_period,
    _matches_term,
    parse_catho_links,
    parse_city_uf,
    parse_jsonld_job,
    parse_programathor_links,
    parse_remoteok_jobs,
    parse_remotive_jobs,
    parse_vagas_links,
)
from app.main import app
from tests.conftest import JOB_BI, RESUME_BI

_JSONLD_DATA = {
    "@context": "https://schema.org",
    "@type": "JobPosting",
    "title": "Analista de BI Pleno",
    "description": f"<p>{JOB_BI}</p>",
    "datePosted": "2026-12-01T10:00:00Z",
    "hiringOrganization": {"@type": "Organization", "name": "Empresa Brasil"},
    "jobLocation": {"@type": "Place", "address": {"addressLocality": "Recife", "addressRegion": "PE"}},
}
JSONLD_PAGE = (
    f'<html><head><script type="application/ld+json">{json.dumps(_JSONLD_DATA)}</script></head><body></body></html>'
)


class FakeMultiSource:
    def __init__(self, failing: set[str] | None = None):
        self.failing = failing or set()

    def search_source(
        self, source: str, *, term: str, location: str, period: str = "7d", work_mode: str = "todos", limit: int = 10
    ) -> list[ExternalJob]:
        if source in self.failing:
            raise JobSourceError(f"falha simulada em {source}")
        return [
            ExternalJob(
                title=f"Dev Python ({source})",
                company=f"Empresa {source}",
                location="Remoto" if work_mode == "remoto" else "Recife, PE",
                url=f"https://{source}.example.com/vaga/1",
                description=JOB_BI,
                source=source,
                posted_at="2026-12-05",
            )
        ][:limit]

    def fetch_url(self, url: str) -> ExternalJob:
        return ExternalJob(
            title="Dev Python Vagas.com",
            company="Empresa Brasil",
            location="São Paulo, SP",
            url=url,
            description=JOB_BI,
            source="vagas",
        )


def test_parse_jsonld_job_extrai_campos_padrao():
    job = parse_jsonld_job(JSONLD_PAGE, "https://www.vagas.com.br/vagas/v1/bi", "vagas")
    assert job is not None
    assert (job.title, job.company, job.location, job.posted_at) == (
        "Analista de BI Pleno",
        "Empresa Brasil",
        "Recife, PE",
        "2026-12-01",
    )
    assert "Power BI" in job.description


def test_parsers_de_links_dos_portais():
    vagas_html = '<a class="link-detalhes-vaga" href="/vagas/v123/dev-python?ref=1">A</a><a href="/outro">B</a>'
    assert parse_vagas_links(vagas_html, 5) == ["https://www.vagas.com.br/vagas/v123/dev-python"]

    catho_html = '<a href="/vagas/desenvolvedor-python/98765">A</a><a href="/vagas/python/">B</a>'
    assert parse_catho_links(catho_html, 5) == ["https://www.catho.com.br/vagas/desenvolvedor-python/98765"]

    pthor_html = '<a href="/jobs/33685-dev-python">A</a><a href="/jobs/new">B</a>'
    assert parse_programathor_links(pthor_html, 5) == ["https://programathor.com.br/jobs/33685-dev-python"]


def test_parsers_remotive_e_remoteok():
    remotive = parse_remotive_jobs(
        {
            "jobs": [
                {
                    "title": "Python Engineer",
                    "company_name": "RemoteCo",
                    "url": "https://remotive.com/jobs/1",
                    "candidate_required_location": "Worldwide",
                    "publication_date": "2026-12-06T00:00:00",
                    "description": f"<p>{JOB_BI}</p>",
                }
            ]
        },
        limit=5,
    )
    assert len(remotive) == 1 and remotive[0].source == "remotive" and "Worldwide" in (remotive[0].location or "")

    remoteok = parse_remoteok_jobs(
        [
            {"legal": "notice"},
            {
                "position": "Senior Python Backend",
                "company": "GlobalTech",
                "url": "https://remoteok.com/remote-jobs/1",
                "tags": ["python", "fastapi"],
                "location": "Worldwide",
                "date": "2026-12-06",
                "description": JOB_BI,
            },
            {
                "position": "iOS Swift Developer",
                "company": "Other",
                "url": "https://remoteok.com/remote-jobs/2",
                "tags": ["swift"],
                "description": JOB_BI,
            },
        ],
        term="python fastapi",
        limit=5,
    )
    assert len(remoteok) == 1 and remoteok[0].title == "Senior Python Backend"


def test_busca_multi_portais_salva_e_tolera_falha_parcial(client):
    client.post("/resumes/text", json={"name": "BI", "text": RESUME_BI})
    app.dependency_overrides[get_multi_source_client] = lambda: FakeMultiSource(failing={"catho"})
    try:
        response = client.post(
            "/jobs/search",
            json={"term": "python", "sources": ["vagas", "catho", "remotive"], "limit": 6},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["created"] == 2
    assert body["by_source"] == {"vagas": 1, "catho": 0, "remotive": 1}
    assert {j["source"] for j in body["jobs"]} == {"vagas", "remotive"}
    assert len(body["warnings"]) == 1 and "Catho" in body["warnings"][0]


def test_importar_link_de_portal_externo(client):
    app.dependency_overrides[get_multi_source_client] = lambda: FakeMultiSource()
    try:
        response = client.post(
            "/jobs/import-url",
            json={"url": "https://www.vagas.com.br/vagas/v12345/dev-python"},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["job"]["source"] == "vagas"
    assert response.json()["job"]["title"] == "Dev Python Vagas.com"


def test_filtros_de_cidade_periodo_e_termo():
    assert parse_city_uf("recife") == ("recife", "pe")
    assert parse_city_uf("São Paulo, SP") == ("sao-paulo", "sp")
    assert parse_city_uf("Brasil") == (None, None)

    assert _matches_location("Recife, PE", "recife")
    assert not _matches_location("São Paulo, SP", "recife")
    assert not _matches_location("Remoto (US Only)", "recife")

    ref = date(2026, 12, 7)
    assert _matches_period("2026-12-07", "24h", today=ref)
    assert _matches_period("2026-12-06", "24h", today=ref)
    assert not _matches_period("2026-12-04", "24h", today=ref)
    assert _matches_period("2026-12-01", "7d", today=ref)
    assert not _matches_period("2026-11-20", "7d", today=ref)

    assert _matches_term("Desenvolvedor Python Jr", "python junior", title="Desenvolvedor Python Jr")
    assert _matches_term("Desenvolvedor Python com FastAPI", "python junior", title="Desenvolvedor Python")
    assert not _matches_term("Analista Administrativo Júnior", "python junior", title="Analista Administrativo Júnior")
    assert not _matches_term("Desenvolvedor Python Sênior", "python junior", title="Desenvolvedor Python Sênior")


def test_filtro_junior_descarta_pleno_e_lideranca():
    for title in ("Analista de Segurança Pleno", "Tech Lead Python", "Head de Dados", "Engineering Manager"):
        assert not _matches_term(f"{title}. Requisitos: Python.", "python jr", title=title)
    assert _matches_term("Estágio em Dados. Python e SQL.", "python jr", title="Estágio em Dados")


def test_termo_so_na_descricao_exige_titulo_de_tecnologia():
    descricao = "Conhecimentos em Power BI, SQL ou Python."
    assert not _matches_term(descricao, "python", title="Gestor de Tráfego")
    assert not _matches_term(descricao, "python", title="Analista de Controladoria")
    assert _matches_term(descricao, "python", title="Desenvolvedor Back-end")
    assert _matches_term(descricao, "python", title="Analista de Sistemas")
    assert _matches_term(descricao, "python", title="Python Developer")


def test_modalidade_de_trabalho():
    # todos: presencial na cidade + remoto aberto ao Brasil
    assert _matches_location("Recife, PE", "recife", "todos")
    assert _matches_location("Remoto", "recife", "todos")
    assert _matches_location("Remoto (LATAM)", "recife", "todos")
    assert not _matches_location("Remoto (USA Only)", "recife", "todos")
    assert not _matches_location("São Paulo, SP", "recife", "todos")
    # presencial: só na cidade, nada remoto
    assert _matches_location("Recife, PE", "recife", "presencial")
    assert not _matches_location("Remoto", "recife", "presencial")
    assert not _matches_location("Home office", "", "presencial")
    # remoto: só remoto, qualquer cidade
    assert _matches_location("Remoto", "recife", "remoto")
    assert not _matches_location("Recife, PE", "recife", "remoto")


class RecordingMultiSource(FakeMultiSource):
    def __init__(self):
        super().__init__()
        self.modes: list[str] = []

    def search_source(self, source: str, **kwargs) -> list[ExternalJob]:
        self.modes.append(kwargs["work_mode"])
        return super().search_source(source, **kwargs)


def test_busca_envia_modalidade_para_os_portais(client):
    fake = RecordingMultiSource()
    app.dependency_overrides[get_multi_source_client] = lambda: fake
    try:
        body = {"term": "python", "location": "Recife", "sources": ["vagas"], "limit": 1}
        for extra in ({}, {"work_mode": "presencial"}, {"work_mode": "remoto"}, {"remote": True}):
            assert client.post("/jobs/search", json={**body, **extra}).status_code == 200
        assert fake.modes == ["todos", "presencial", "remoto", "remoto"]
    finally:
        app.dependency_overrides.pop(get_multi_source_client, None)


def test_gupy_converte_vagas_e_aplica_filtros():
    from app.integrations.jobs.sources import gupy_queries, parse_gupy_jobs

    payload = {
        "data": [
            {
                "name": "Desenvolvedor Backend Júnior",
                "jobUrl": "https://acme.gupy.io/job/1",
                "description": "<p>Python, FastAPI e SQL.</p>",
                "careerPageName": "ACME",
                "city": "Recife",
                "state": "Pernambuco",
                "workplaceType": "hybrid",
                "publishedDate": "2026-12-05T10:00:00Z",
            },
            {
                "name": "Desenvolvedor Backend Sênior",
                "jobUrl": "https://acme.gupy.io/job/2",
                "description": "Python",
                "workplaceType": "remote",
                "publishedDate": "2026-12-05T10:00:00Z",
            },
            {
                "name": "Desenvolvedor Java Júnior",
                "jobUrl": "https://acme.gupy.io/job/3",
                "description": "Java e Spring",
                "workplaceType": "remote",
                "publishedDate": "2026-12-05T10:00:00Z",
            },
            {
                "name": "Desenvolvedor Python Júnior",
                "jobUrl": "https://acme.gupy.io/job/4",
                "description": "Python",
                "workplaceType": "remote",
                "publishedDate": "2026-10-01T10:00:00Z",  # fora do período
            },
        ]
    }
    jobs = parse_gupy_jobs(payload, "python jr", "30d", today=date(2026, 12, 9))
    assert [(j.title, j.company, j.location, j.source) for j in jobs] == [
        ("Desenvolvedor Backend Júnior", "ACME", "Recife, Pernambuco (híbrido)", "gupy")
    ]
    assert jobs[0].description == "Python, FastAPI e SQL."

    # Tecnologia: busca também pelos cargos; cargo: busca só por ele. Nível sai da consulta.
    assert gupy_queries("python jr")[0] == "python" and "desenvolvedor" in gupy_queries("python jr")
    assert gupy_queries("desenvolvedor backend junior") == ["desenvolvedor backend"]


def test_filtro_junior_reconhece_outros_niveis():
    for title in ("Desenvolvedor PL - Segurança", "Data Science | Mid", "Desenvolvedor II"):
        assert not _matches_term(f"{title} python", "python jr", title=title)
    assert _matches_term("Desenvolvedor PL/SQL Júnior python", "python jr", title="Desenvolvedor PL/SQL Júnior")
