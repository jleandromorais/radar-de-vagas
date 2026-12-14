import pytest

from app.integrations.jobs.linkedin import (
    LinkedInBlocked,
    LinkedInClient,
    LinkedInError,
    job_id_from_url,
    parse_posting,
    parse_search,
)

SEARCH_HTML = """
<li><div class="base-card base-search-card job-search-card" data-entity-urn="urn:li:jobPosting:111">
  <a class="base-card__full-link" href="https://br.linkedin.com/jobs/view/analista-de-bi-at-acme-111?refId=x"></a>
  <h3 class="base-search-card__title"> Analista de BI </h3>
  <h4 class="base-search-card__subtitle"><a>ACME</a></h4>
  <span class="job-search-card__location">Recife, PE</span>
  <time class="job-search-card__listdate" datetime="2026-11-28">2 dias atrás</time>
</div></li>
<li><div class="base-search-card" data-entity-urn="urn:li:jobPosting:222">
  <h3 class="base-search-card__title">Dev Python</h3>
</div></li>
<li><div class="base-search-card"><h3>Sem id</h3></div></li>
"""

POSTING_HTML = """
<section class="top-card-layout">
  <h2 class="top-card-layout__title">Analista de BI</h2>
  <a class="topcard__org-name-link">ACME</a>
  <span class="topcard__flavor topcard__flavor--bullet">Recife, PE</span>
  <span class="posted-time-ago__text">há 2 dias</span>
</section>
<div class="show-more-less-html__markup"><p>Power BI, DAX e SQL.</p><ul><li>Dashboards</li></ul></div>
"""


class FakeResponse:
    def __init__(self, status_code: int = 200, text: str = ""):
        self.status_code, self.text = status_code, text

    @property
    def ok(self) -> bool:
        return self.status_code < 400


class FakeHttp:
    """Responde conforme um trecho da URL e registra as chamadas."""

    def __init__(self, routes: dict[str, FakeResponse]):
        self.routes, self.calls = routes, []

    def get(self, url, params=None, **_):
        self.calls.append((url, params))
        for fragment, response in self.routes.items():
            if fragment in url:
                return response
        return FakeResponse(404)


@pytest.mark.parametrize("url", [
    "https://www.linkedin.com/jobs/view/123456",
    "https://br.linkedin.com/jobs/view/analista-de-bi-at-acme-123456?trk=abc",
    "https://www.linkedin.com/jobs/collections/recommended/?currentJobId=123456",
    "123456",
])
def test_job_id_from_url(url):
    assert job_id_from_url(url) == "123456"


def test_job_id_from_url_invalido():
    with pytest.raises(ValueError):
        job_id_from_url("https://www.google.com")


def test_parse_search():
    jobs = parse_search(SEARCH_HTML)
    assert [j.job_id for j in jobs] == ["111", "222"]
    assert jobs[0].title == "Analista de BI" and jobs[0].company == "ACME"
    assert jobs[0].location == "Recife, PE" and jobs[0].posted_at == "2026-11-28"
    assert jobs[0].url == "https://www.linkedin.com/jobs/view/111"


def test_parse_posting():
    job = parse_posting(POSTING_HTML, "111")
    assert job.title == "Analista de BI" and job.company == "ACME"
    assert "Power BI" in job.description and "Dashboards" in job.description


def test_parse_posting_sem_descricao():
    with pytest.raises(LinkedInError):
        parse_posting('<h2 class="top-card-layout__title">X</h2>', "1")


def test_search_traz_descricoes_e_respeita_limite():
    http = FakeHttp({
        "seeMoreJobPostings": FakeResponse(200, SEARCH_HTML),
        "jobPosting/": FakeResponse(200, POSTING_HTML),
    })
    jobs = LinkedInClient(http, pause=0).search("analista de bi", "Recife", period="24h", work_mode="remoto", limit=1)
    assert len(jobs) == 1 and jobs[0].description
    params = http.calls[0][1]
    assert params["f_TPR"] == "r86400" and params["f_WT"] == "2" and params["start"] == 0


def test_fetch_job_usa_pagina_publica_se_api_falhar():
    http = FakeHttp({"jobPosting/": FakeResponse(500), "jobs/view/": FakeResponse(200, POSTING_HTML)})
    job = LinkedInClient(http, pause=0).fetch_job("https://www.linkedin.com/jobs/view/111")
    assert job.title == "Analista de BI"


def test_bloqueio_429_gera_erro_claro():
    http = FakeHttp({"seeMoreJobPostings": FakeResponse(429)})
    with pytest.raises(LinkedInBlocked, match="429"):
        LinkedInClient(http, pause=0).search("bi")
