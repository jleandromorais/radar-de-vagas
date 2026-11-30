from tests.conftest import JOB_BI, RESUME_BI, RESUME_FRONT


def test_fluxo_curriculos_e_vaga(client):
    r1 = client.post("/resumes/text", json={"name": "BI", "text": RESUME_BI})
    r2 = client.post("/resumes/text", json={"name": "Front", "text": RESUME_FRONT})
    assert r1.status_code == 201 and r2.status_code == 201
    assert len(client.get("/resumes").json()) == 2

    job = client.post("/jobs/manual", json={"title": "Analista de BI", "company": "ACME", "description": JOB_BI})
    assert job.status_code == 201
    body = job.json()
    assert body["recommended_resume_id"] == r1.json()["id"]
    assert len(body["analyses"]) == 2
    assert body["analyses"][0]["score"] >= body["analyses"][1]["score"]

    lista = client.get("/jobs").json()
    assert lista[0]["best_resume_name"] == "BI" and lista[0]["applied"] is False


def test_curriculo_novo_e_analisado_contra_vagas_existentes(client):
    job_id = client.post("/jobs/manual", json={"title": "Analista de BI", "description": JOB_BI}).json()["job"]["id"]
    client.post("/resumes/text", json={"name": "BI", "text": RESUME_BI})
    detail = client.get(f"/jobs/{job_id}").json()
    assert len(detail["analyses"]) == 1 and detail["job"]["best_score"] > 0


def test_upload_arquivo_txt_e_formato_invalido(client):
    ok = client.post("/resumes", files={"file": ("cv.txt", RESUME_BI.encode(), "text/plain")}, data={"name": "Meu CV"})
    assert ok.status_code == 201 and ok.json()["name"] == "Meu CV"
    bad = client.post("/resumes", files={"file": ("cv.png", b"x" * 100, "image/png")})
    assert bad.status_code == 422


def test_apagar_curriculo_recalcula_melhor(client):
    bi = client.post("/resumes/text", json={"name": "BI", "text": RESUME_BI}).json()["id"]
    client.post("/resumes/text", json={"name": "Front", "text": RESUME_FRONT})
    job_id = client.post("/jobs/manual", json={"title": "Analista de BI", "description": JOB_BI}).json()["job"]["id"]
    assert client.delete(f"/resumes/{bi}").status_code == 204
    detail = client.get(f"/jobs/{job_id}").json()
    assert len(detail["analyses"]) == 1
    assert detail["recommended_resume_id"] != bi
