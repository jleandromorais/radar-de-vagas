import pytest

from app.api.deps import get_linkedin_client
from app.integrations.jobs.linkedin import LinkedInBlocked, LinkedInJob
from app.main import app
from tests.conftest import JOB_BI, RESUME_BI


class FakeLinkedIn:
    def __init__(self, error: Exception | None = None):
        self.error, self.fetches = error, 0

    @staticmethod
    def _job(job_id: str, title: str = "Analista de BI") -> LinkedInJob:
        return LinkedInJob(job_id=job_id, title=title, company="ACME", location="Recife", description=JOB_BI)

    def fetch_job(self, url: str) -> LinkedInJob:
        if self.error:
            raise self.error
        self.fetches += 1
        return self._job(url.rsplit("/", 1)[-1])

    def search(self, term, location, period, work_mode, limit):
        if self.error:
            raise self.error
        sem_descricao = LinkedInJob(job_id="999", title="Sem descrição")
        return [self._job("111"), self._job("222", "Dev Python"), sem_descricao][:limit]


@pytest.fixture()
def use_linkedin():
    def install(fake: FakeLinkedIn) -> FakeLinkedIn:
        app.dependency_overrides[get_linkedin_client] = lambda: fake
        return fake

    yield install
    app.dependency_overrides.clear()


def test_busca_salva_analisa_e_nao_duplica(client, use_linkedin):
    use_linkedin(FakeLinkedIn())
    client.post("/resumes/text", json={"name": "BI", "text": RESUME_BI})
    body = {"term": "analista de bi", "location": "Recife"}

    first = client.post("/jobs/search", json=body).json()
    assert (first["found"], first["created"], first["already_saved"]) == (2, 2, 0)  # a sem descrição fica de fora
    assert all(j["best_score"] for j in first["jobs"])
    assert first["jobs"][0]["url"].startswith("https://www.linkedin.com/jobs/view/")

    second = client.post("/jobs/search", json=body).json()
    assert (second["created"], second["already_saved"]) == (0, 2)
    assert len(client.get("/jobs").json()) == 2


def test_importar_por_url_reaproveita_vaga_existente(client, use_linkedin):
    fake = use_linkedin(FakeLinkedIn())
    first = client.post("/jobs/import-url", json={"url": "https://br.linkedin.com/jobs/view/analista-de-bi-at-acme-555?trk=x"})
    assert first.status_code == 200 and first.json()["job"]["source"] == "url"

    again = client.post("/jobs/import-url", json={"url": "https://www.linkedin.com/jobs/view/555"})
    assert again.json()["job"]["id"] == first.json()["job"]["id"]
    assert fake.fetches == 1


def test_url_invalida_da_422(client, use_linkedin):
    use_linkedin(FakeLinkedIn())
    assert client.post("/jobs/import-url", json={"url": "https://exemplo.com"}).status_code == 422


def test_bloqueio_do_linkedin_vira_429(client, use_linkedin):
    use_linkedin(FakeLinkedIn(LinkedInBlocked("erro 429")))
    response = client.post("/jobs/search", json={"term": "bi"})
    assert response.status_code == 429 and "429" in response.json()["detail"]


def test_remoto_mais_presencial_busca_cidade_e_remoto_no_brasil(client, use_linkedin):
    class Recording(FakeLinkedIn):
        def __init__(self):
            super().__init__()
            self.calls = []

        def search(self, term, location, period, work_mode, limit):
            self.calls.append((location, work_mode, limit))
            return super().search(term, location, period, work_mode, limit)

    fake = use_linkedin(Recording())
    client.post("/jobs/search", json={"term": "react", "location": "Recife", "limit": 4})
    assert fake.calls == [("Recife", "todos", 2), ("Brasil", "remoto", 2)]

    fake.calls.clear()
    client.post("/jobs/search", json={"term": "react", "location": "Recife", "work_mode": "presencial", "limit": 4})
    assert fake.calls == [("Recife", "presencial", 4)]
