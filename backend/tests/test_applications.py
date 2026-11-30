import pytest

from tests.conftest import JOB_BI, RESUME_BI, RESUME_FRONT


@pytest.fixture()
def setup(client):
    """Dois currículos e uma vaga de BI já analisada."""
    bi = client.post("/resumes/text", json={"name": "BI", "text": RESUME_BI}).json()["id"]
    front = client.post("/resumes/text", json={"name": "Front", "text": RESUME_FRONT}).json()["id"]
    job = client.post("/jobs/manual", json={
        "title": "Analista de BI", "company": "ACME", "url": "https://acme.com/vaga", "description": JOB_BI,
    }).json()["job"]
    return {"bi": bi, "front": front, "job": job}


def test_candidatura_a_partir_da_vaga_puxa_dados_e_melhor_curriculo(client, setup):
    response = client.post("/applications", json={"job_id": setup["job"]["id"]})
    assert response.status_code == 201
    body = response.json()
    assert (body["company"], body["role"], body["url"]) == ("ACME", "Analista de BI", "https://acme.com/vaga")
    assert body["resume_id"] == setup["bi"] and body["resume_name"] == "BI"
    assert body["score"] == setup["job"]["best_score"]
    assert body["status"] == "enviado"


def test_candidatura_com_outro_curriculo_usa_a_nota_dele(client, setup):
    body = client.post("/applications", json={"job_id": setup["job"]["id"], "resume_id": setup["front"]}).json()
    assert body["resume_name"] == "Front" and body["score"] < setup["job"]["best_score"]


def test_nao_duplica_candidatura_da_mesma_vaga(client, setup):
    client.post("/applications", json={"job_id": setup["job"]["id"]})
    assert client.post("/applications", json={"job_id": setup["job"]["id"]}).status_code == 409


def test_candidatura_manual_exige_empresa_e_cargo(client):
    assert client.post("/applications", json={"company": "ACME"}).status_code == 422
    ok = client.post("/applications", json={
        "company": "Beta", "role": "Dev", "channel": "Gupy", "applied_at": "2026-11-01",
    })
    assert ok.status_code == 201 and ok.json()["applied_at"] == "2026-11-01" and ok.json()["score"] is None


def test_curriculo_inexistente_da_404(client):
    assert client.post("/applications", json={"company": "A", "role": "B", "resume_id": 999}).status_code == 404


def test_atualizar_status_e_trocar_curriculo_recalcula_nota(client, setup):
    created = client.post("/applications", json={"job_id": setup["job"]["id"]}).json()
    updated = client.patch(f"/applications/{created['id']}", json={
        "status": "entrevista", "notes": "Entrevista dia 05", "resume_id": setup["front"],
    }).json()
    assert updated["status"] == "entrevista" and updated["notes"] == "Entrevista dia 05"
    assert updated["score"] < created["score"]
    assert client.patch(f"/applications/{created['id']}", json={"status": "inventado"}).status_code == 422


def test_filtros_da_lista(client):
    for company, role, status in (("ACME", "Analista de BI", "enviado"), ("Beta", "Dev Python", "entrevista")):
        created = client.post("/applications", json={"company": company, "role": role}).json()
        client.patch(f"/applications/{created['id']}", json={"status": status})

    assert [a["company"] for a in client.get("/applications", params={"status": "entrevista"}).json()] == ["Beta"]
    assert [a["company"] for a in client.get("/applications", params={"q": "analista"}).json()] == ["ACME"]
    assert len(client.get("/applications").json()) == 2


def test_apagar_vaga_mantem_candidatura(client, setup):
    created = client.post("/applications", json={"job_id": setup["job"]["id"]}).json()
    client.delete(f"/jobs/{setup['job']['id']}")
    kept = client.get(f"/applications/{created['id']}").json()
    assert kept["job_id"] is None and kept["company"] == "ACME"


def test_apagar_candidatura(client):
    created = client.post("/applications", json={"company": "A", "role": "B"}).json()
    assert client.delete(f"/applications/{created['id']}").status_code == 204
    assert client.get(f"/applications/{created['id']}").status_code == 404
