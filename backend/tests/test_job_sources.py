import json
from datetime import date

from app.main import app
from app.routers.jobs import get_multi_source_client
from app.services.job_sources import (
    ExternalJob,
    JobSourceError,
    _matches_location,
    _matches_period,
    _matches_term,
    _parse_city_uf,
    parse_catho_links,
    parse_jsonld_job,
    parse_programathor_links,
    parse_remoteok_jobs,
    parse_remotive_jobs,
    parse_vagas_links,
)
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
        self, source: str, *, term: str, location: str, period: str = "7d", remote: bool = False, limit: int = 10
    ) -> list[ExternalJob]:
        if source in self.failing:
            raise JobSourceError(f"falha simulada em {source}")
        return [
            ExternalJob(
                title=f"Dev Python ({source})",
                company=f"Empresa {source}",
                location="Remoto" if remote else "Recife, PE",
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
    assert _parse_city_uf("recife") == ("recife", "pe")
    assert _parse_city_uf("São Paulo, SP") == ("sao-paulo", "sp")
    assert _parse_city_uf("Brasil") == (None, None)

    assert _matches_location("Recife, PE", "recife", remote_only=False)
    assert not _matches_location("São Paulo, SP", "recife", remote_only=False)
    assert not _matches_location("Remoto (US Only)", "recife", remote_only=False)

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
