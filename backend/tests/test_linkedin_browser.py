import pytest

from app.api.deps import get_linkedin_client
from app.integrations.jobs.linkedin import LinkedInError
from app.integrations.jobs.linkedin_browser import (
    LinkedInLoginRequired,
    has_session_cookie,
    parse_job_ids,
    parse_logged_posting,
    search_url,
)
from app.main import app

SEARCH_HTML = """
<ul>
  <li data-occludable-job-id="4100000001"><a href="/jobs/view/4100000001/?refId=x">Dev Python</a></li>
  <li data-job-id="4100000002"><a href="/jobs/view/4100000002/">Analista</a></li>
  <li><a href="/jobs/view/4100000001/">repetida</a></li>
  <li><a href="/company/123/">empresa</a></li>
</ul>
"""

POSTING_HTML = """
<html><head><title>Desenvolvedor Python | Empresa X | LinkedIn</title></head><body>
  <div class="job-details-jobs-unified-top-card__job-title"><h1>Desenvolvedor Python</h1></div>
  <div class="job-details-jobs-unified-top-card__company-name"><a>Empresa X</a></div>
  <div class="job-details-jobs-unified-top-card__tertiary-description-container"><span>Recife, PE</span></div>
  <div id="job-details"><p>Buscamos pessoa desenvolvedora Python com FastAPI e SQL.</p></div>
</body></html>
"""

POSTING_NEW_LAYOUT = """
<html><head><title>Analista de Dados | Empresa Y | LinkedIn</title></head><body>
  <div class="juqx"><div class="juqy"><h2 class="juqz">Sobre a vaga</h2></div>
    <p>Power BI, SQL e Python para dashboards financeiros, com modelagem dimensional e automação de relatórios.</p>
    <span>…</span><button>mais</button>
  </div>
</body></html>
"""

SEARCH_NEW_LAYOUT = """
<div componentkey="job-card-component-ref-4497894735"><a href="?currentJobId=4497894735">A</a></div>
<div componentkey="job-card-component-ref-4496538368"><a href="?currentJobId=4496538368">B</a></div>
"""


def test_parse_job_ids_sem_repetir_e_em_ordem():
    assert parse_job_ids(SEARCH_HTML) == ["4100000001", "4100000002"]


def test_parse_job_ids_layout_novo():
    assert parse_job_ids(SEARCH_NEW_LAYOUT) == ["4497894735", "4496538368"]


def test_parse_logged_posting_le_os_campos():
    job = parse_logged_posting(POSTING_HTML, "4100000001")
    assert (job.title, job.company, job.location) == ("Desenvolvedor Python", "Empresa X", "Recife, PE")
    assert "FastAPI" in job.description
    assert job.url == "https://www.linkedin.com/jobs/view/4100000001"


def test_parse_logged_posting_usa_titulo_da_pagina_quando_as_classes_mudam():
    job = parse_logged_posting(POSTING_NEW_LAYOUT, "1")
    assert (job.title, job.company) == ("Analista de Dados", "Empresa Y")
    assert "Power BI" in job.description


def test_parse_logged_posting_sem_descricao_falha():
    with pytest.raises(LinkedInError):
        parse_logged_posting("<html><title>x</title></html>", "1")


def test_search_url_com_filtros():
    url = search_url("python", "recife", "24h", work_mode="remoto")
    assert "keywords=python" in url and "location=recife" in url
    assert "f_TPR=r86400" in url and "f_WT=2" in url
    assert "f_WT=1%2C3" in search_url("python", "recife", "7d", work_mode="presencial")
    assert "f_WT" not in search_url("python", "recife", "7d", work_mode="todos")


def test_status_comeca_desconectado(client):
    assert client.get("/linkedin/status").json()["status"] in {"desconectado", "conectado", "indisponivel"}


def test_sem_chrome_linkedin_fica_indisponivel(client, monkeypatch, tmp_path):
    """Na nuvem não há Chrome: o botão some e a busca usa as páginas públicas."""
    import app.integrations.jobs.linkedin_browser as browser

    monkeypatch.delenv("CHROME_PATH", raising=False)
    monkeypatch.setattr(browser, "CHROME_PATHS", (tmp_path / "chrome.exe",))
    assert client.get("/linkedin/status").json()["status"] == "indisponivel"
    response = client.post("/linkedin/connect")
    assert response.status_code == 502
    assert "seu computador" in response.json()["detail"]


def test_sessao_expirada_vira_401(client):
    class Expired:
        def search(self, *args, **kwargs):
            raise LinkedInLoginRequired("Conecte sua conta do LinkedIn.")

    app.dependency_overrides[get_linkedin_client] = lambda: Expired()
    try:
        response = client.post("/jobs/search", json={"term": "python"})
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 401
    assert "Conecte" in response.json()["detail"]


def _cookie_db(profile, name: str, host: str) -> None:
    import sqlite3

    db = profile / "Default" / "Network" / "Cookies"
    db.parent.mkdir(parents=True)
    with sqlite3.connect(db) as conn:
        conn.execute("CREATE TABLE cookies (name TEXT, host_key TEXT)")
        conn.execute("INSERT INTO cookies VALUES (?, ?)", (name, host))


def test_has_session_cookie_encontra_o_login(tmp_path):
    _cookie_db(tmp_path, "li_at", ".www.linkedin.com")
    assert has_session_cookie(tmp_path)


def test_has_session_cookie_sem_login(tmp_path):
    _cookie_db(tmp_path, "bcookie", ".linkedin.com")
    assert not has_session_cookie(tmp_path)
    assert not has_session_cookie(tmp_path / "vazio")


def test_descricao_do_layout_novo_sem_titulo_nem_botao_mais():
    description = parse_logged_posting(POSTING_NEW_LAYOUT, "1").description
    assert description.startswith("Power BI")
    assert not description.endswith("mais")
