"""Configuração para rodar na nuvem: URL do Postgres, sites liberados e senha de acesso."""
from app.core.config import load_settings
from app.core.database import normalize_database_url


def test_aceita_varios_sites_separados_por_virgula(monkeypatch):
    monkeypatch.setenv("FRONTEND_ORIGIN", "http://localhost:3000, https://jobpilot.vercel.app/")
    assert load_settings().frontend_origins == ["http://localhost:3000", "https://jobpilot.vercel.app"]


def test_url_do_postgres_usa_driver_psycopg():
    assert normalize_database_url("postgres://u:s@h/db") == "postgresql+psycopg://u:s@h/db"
    assert normalize_database_url("postgresql://u:s@h/db?sslmode=require") == (
        "postgresql+psycopg://u:s@h/db?sslmode=require"
    )
    assert normalize_database_url("sqlite:///app.db") == "sqlite:///app.db"


def test_sem_senha_a_api_fica_aberta(client, monkeypatch):
    monkeypatch.delenv("APP_PASSWORD", raising=False)
    assert client.get("/jobs").status_code == 200


def test_com_senha_bloqueia_quem_nao_envia(client, monkeypatch):
    monkeypatch.setenv("APP_PASSWORD", "segredo")
    response = client.get("/jobs")
    assert response.status_code == 401
    assert response.json()["code"] == "access_required"
    assert client.get("/jobs", headers={"X-Access-Key": "errada"}).status_code == 401


def test_com_senha_libera_quem_envia_a_certa(client, monkeypatch):
    monkeypatch.setenv("APP_PASSWORD", "segredo")
    headers = {"X-Access-Key": "segredo"}
    assert client.get("/jobs", headers=headers).status_code == 200
    assert client.get("/auth/check", headers=headers).status_code == 204


def test_health_e_preflight_nao_pedem_senha(client, monkeypatch):
    monkeypatch.setenv("APP_PASSWORD", "segredo")
    assert client.get("/health").status_code == 200
    preflight = client.options(
        "/jobs",
        headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "GET"},
    )
    assert preflight.status_code == 200


def test_resposta_401_tem_cors_para_o_site_ler(client, monkeypatch):
    monkeypatch.setenv("APP_PASSWORD", "segredo")
    response = client.get("/jobs", headers={"Origin": "http://localhost:3000"})
    assert response.status_code == 401
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
