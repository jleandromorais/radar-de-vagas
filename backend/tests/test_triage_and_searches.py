from app.api.deps import get_multi_source_client
from app.integrations.jobs.sources import ExternalJob, JobSourceError
from app.main import app
from app.services.triage import clean_terms, job_key, title_excluded
from tests.conftest import JOB_BI, RESUME_BI


class FakePortals:
    """Cada portal devolve as vagas configuradas; conta quantas buscas recebeu."""

    def __init__(self, jobs_by_source: dict[str, list[ExternalJob]], failing: set[str] | None = None):
        self.jobs_by_source = jobs_by_source
        self.failing = failing or set()
        self.calls: list[str] = []

    def search_source(self, source: str, **kwargs) -> list[ExternalJob]:
        self.calls.append(kwargs["term"])
        if source in self.failing:
            raise JobSourceError("fora do ar")
        return self.jobs_by_source.get(source, [])[: kwargs["limit"]]


def _job(title: str, company: str, url: str, source: str = "vagas") -> ExternalJob:
    return ExternalJob(title=title, company=company, url=url, description=JOB_BI, source=source, location="Recife, PE")


def _use(portals: FakePortals):
    app.dependency_overrides[get_multi_source_client] = lambda: portals


def _search(client, **extra):
    body = {"term": "analista bi", "location": "Recife", "sources": ["vagas", "catho"], "limit": 10, **extra}
    response = client.post("/jobs/search", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def test_regras_de_triagem():
    assert job_key("Analista de BI Júnior", "ACME S.A.") == job_key("analista de bi junior", "acme sa")
    assert job_key("Analista de BI", None) == ""  # sem empresa não dá para comparar
    assert clean_terms(["Java, PHP", " sênior ", "java"]) == ["java", "php", "senior"]
    assert title_excluded("Desenvolvedor Java Pleno", ["java"])
    assert not title_excluded("Desenvolvedor JavaScript", ["java"])  # palavra inteira
    assert title_excluded("Analista Sênior", ["senior"])


def test_busca_tira_repetidas_entre_portais_e_marca_novas(client):
    portals = FakePortals({
        "vagas": [_job("Analista de BI", "ACME", "https://vagas.example/1")],
        "catho": [
            _job("Analista de BI", "Acme", "https://catho.example/9", "catho"),  # mesma vaga em outro portal
            _job("Analista de Dados", "Beta", "https://catho.example/2", "catho"),
        ],
    })
    _use(portals)
    try:
        client.post("/resumes/text", json={"name": "BI", "text": RESUME_BI})
        first = _search(client)
        assert first["found"] == 2 and first["created"] == 2 and first["skipped"] == 1
        assert sorted(first["new_ids"]) == sorted(job["id"] for job in first["jobs"])

        second = _search(client)
        assert second["created"] == 0 and second["new_ids"] == [] and second["already_saved"] == 2
    finally:
        app.dependency_overrides.clear()


def test_palavras_excluidas_e_vaga_descartada_nao_voltam(client):
    portals = FakePortals({
        "vagas": [
            _job("Analista de BI", "ACME", "https://vagas.example/1"),
            _job("Analista de BI Sênior", "Gama", "https://vagas.example/3"),
        ],
    })
    _use(portals)
    try:
        result = _search(client, sources=["vagas"], exclude=["sênior"])
        assert [job["title"] for job in result["jobs"]] == ["Analista de BI"]
        assert result["skipped"] == 1

        job_id = result["jobs"][0]["id"]
        assert client.post(f"/jobs/{job_id}/dismiss").status_code == 204
        assert client.get(f"/jobs/{job_id}").status_code == 404

        again = _search(client, sources=["vagas"], exclude=["sênior"])
        assert again["found"] == 0 and again["skipped"] == 2
    finally:
        app.dependency_overrides.clear()


def test_buscas_salvas_rodam_juntas(client):
    portals = FakePortals(
        {"vagas": [_job("Analista de BI", "ACME", "https://vagas.example/1")]},
        failing={"catho"},
    )
    _use(portals)
    try:
        created = client.post(
            "/searches", json={"term": "analista bi", "location": "Recife", "period": "7d", "sources": ["vagas"]}
        )
        assert created.status_code == 201
        assert created.json()["name"] == "analista bi · Recife · 7 dias"
        client.post("/searches", json={"name": "Só Catho", "term": "dados", "sources": ["catho"]})

        listed = client.get("/searches").json()
        assert [s["name"] for s in listed] == ["analista bi · Recife · 7 dias", "Só Catho"]

        run_all = client.post("/searches/run-all").json()
        assert run_all["searches"] == 2
        assert run_all["result"]["created"] == 1
        assert any(w.startswith("Só Catho:") for w in run_all["result"]["warnings"])
        assert client.get("/searches").json()[0]["last_run_at"] is not None

        single = client.post(f"/searches/{listed[0]['id']}/run").json()
        assert single["already_saved"] == 1

        assert client.delete(f"/searches/{listed[1]['id']}").status_code == 204
        assert len(client.get("/searches").json()) == 1
    finally:
        app.dependency_overrides.clear()
