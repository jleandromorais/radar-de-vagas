from datetime import UTC, datetime

from app.api.deps import get_multi_source_client
from app.integrations.jobs.sources import ExternalJob, parse_arbeitnow_jobs, parse_github_issues, parse_wwr_rss
from app.main import app

TODAY = datetime.now(UTC).date().isoformat()
TODAY_TS = int(datetime.now(UTC).timestamp())
TODAY_RFC = datetime.now(UTC).strftime("%a, %d %b %Y %H:%M:%S GMT")


def test_parse_github_issues():
    issues = [
        {
            "title": "[Remoto] Desenvolvedor Python Backend @TechBR",
            "html_url": "https://github.com/backend-br/vagas/issues/999",
            "body": (
                "Buscamos dev Python com FastAPI, SQL e Docker para atuar em APIs REST de alta escala "
                "em regime 100% remoto."
            ),
            "created_at": f"{TODAY}T10:00:00Z",
            "labels": [{"name": "Remoto"}, {"name": "Python"}],
        },
        {
            "title": "PR ignorado",
            "html_url": "https://github.com/backend-br/vagas/pull/1",
            "body": "Pull request com Python e FastAPI que deve ser ignorado.",
            "created_at": f"{TODAY}T10:00:00Z",
            "pull_request": {},
        },
    ]
    jobs = parse_github_issues(issues, "Python", "Brasil", "7d", "todos", 10)
    assert len(jobs) == 1
    assert jobs[0].source == "github"
    assert jobs[0].company == "TechBR"
    assert jobs[0].location == "Remoto"


def test_parse_arbeitnow_jobs():
    payload = {
        "data": [
            {
                "title": "Python Backend Engineer",
                "company_name": "CloudCorp",
                "location": "Berlin",
                "remote": True,
                "url": "https://www.arbeitnow.com/jobs/python-backend",
                "description": (
                    "<p>We are hiring a Python engineer with FastAPI, PostgreSQL and Docker experience "
                    "to build scalable APIs.</p>"
                ),
                "tags": ["Python", "FastAPI"],
                "created_at": TODAY_TS,
            }
        ]
    }
    jobs = parse_arbeitnow_jobs(payload, "Python", "7d", "remoto", 10)
    assert len(jobs) == 1
    assert jobs[0].source == "arbeitnow"
    assert jobs[0].company == "CloudCorp"
    assert jobs[0].location == "Remoto"


def test_parse_wwr_rss():
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0"><channel>
      <item>
        <title>Acme Inc: Senior Python Developer</title>
        <link>https://weworkremotely.com/remote-jobs/acme-python</link>
        <pubDate>{TODAY_RFC}</pubDate>
        <region>Anywhere in the World</region>
        <description><![CDATA[<p>Build backend services in Python, FastAPI and PostgreSQL.</p>]]></description>
      </item>
    </channel></rss>"""
    jobs = parse_wwr_rss(xml, "Python", "7d", 10)
    assert len(jobs) == 1
    assert jobs[0].source == "wwr"
    assert jobs[0].company == "Acme Inc"
    assert jobs[0].title == "Senior Python Developer"


class FakeParallelClient:
    def search_source(self, source, *, term, location, period="7d", work_mode="todos", limit=10):
        if source == "github":
            return [
                ExternalJob(
                    title="Dev Python Pleno",
                    company="Empresa Alpha",
                    location="Remoto",
                    url="https://github.com/backend-br/vagas/issues/123",
                    description="Vaga Python com FastAPI, PostgreSQL e testes automatizados em ambiente ágil.",
                    source="github",
                )
            ]
        if source == "wwr":
            return [
                ExternalJob(
                    title="Dev Python Pleno",
                    company="Empresa Alpha",
                    location="Remoto",
                    url="https://weworkremotely.com/remote-jobs/alpha-python",
                    description=(
                        "Vaga Python com FastAPI, PostgreSQL, Docker, Kubernetes, CI/CD, observabilidade e "
                        "testes automatizados em ambiente ágil com squad multidisciplinar e arquitetura distribuída."
                    ),
                    source="wwr",
                )
            ]
        return []


def test_parallel_search_enriches_duplicate_and_favorite_toggle(client):
    app.dependency_overrides[get_multi_source_client] = lambda: FakeParallelClient()
    try:
        # Busca paralela em duas fontes com vaga gêmea -> deduplica em 1 vaga
        res = client.post(
            "/jobs/search",
            json={"term": "Python", "location": "Brasil", "sources": ["github", "wwr"], "limit": 10},
        )
        assert res.status_code == 200
        body = res.json()
        assert body["created"] == 1
        job_id = body["jobs"][0]["id"]

        # Em nova busca na fonte com descrição mais longa, enriquece a vaga existente sem duplicar
        res2 = client.post(
            "/jobs/search",
            json={"term": "Python", "location": "Brasil", "sources": ["wwr"], "limit": 10},
        )
        assert res2.status_code == 200
        assert res2.json()["created"] == 0
        detail = client.get(f"/jobs/{job_id}").json()
        assert "Kubernetes" in detail["job"]["description"]

        fav = client.post(f"/jobs/{job_id}/favorite")
        assert fav.status_code == 200
        assert fav.json()["favorite"] is True

        listed = client.get("/jobs").json()
        assert listed[0]["favorite"] is True

        unfav = client.post(f"/jobs/{job_id}/favorite")
        assert unfav.status_code == 200
        assert unfav.json()["favorite"] is False
    finally:
        app.dependency_overrides.pop(get_multi_source_client, None)
