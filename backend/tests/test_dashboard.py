from datetime import date

from app.models import Application
from app.services.dashboard import count_by_month, last_months, percent, usage_by_resume
from tests.conftest import JOB_BI, RESUME_BI, RESUME_FRONT


def test_last_months_vira_o_ano():
    assert last_months(date(2026, 2, 15), 4) == ["2025-11", "2025-12", "2026-01", "2026-02"]


def test_percent_sem_divisao_por_zero():
    assert percent(1, 4) == 25.0 and percent(3, 0) == 0.0


def test_count_by_month_preenche_meses_vazios():
    apps = [Application(company="A", role="B", applied_at=date(2026, 11, 3)) for _ in range(2)]
    months = count_by_month(apps, date(2026, 11, 30))
    assert len(months) == 6 and months[-1].count == 2 and months[0].count == 0


def test_usage_by_resume_conta_entrevistas():
    apps = [
        Application(company="A", role="B", resume_id=1, status="entrevista"),
        Application(company="A", role="B", resume_id=1, status="recusado"),
        Application(company="A", role="B", resume_id=None),
    ]
    usage = usage_by_resume(apps, {1: "BI"})
    assert [(u.name, u.sent, u.interviews) for u in usage] == [("BI", 2, 1), ("Sem currículo informado", 1, 0)]


def test_dashboard_completo(client):
    client.post("/resumes/text", json={"name": "BI", "text": RESUME_BI})
    client.post("/resumes/text", json={"name": "Front", "text": RESUME_FRONT})
    applied_job = client.post("/jobs/manual", json={"title": "Analista de BI", "description": JOB_BI}).json()["job"]
    open_job = client.post("/jobs/manual", json={"title": "Analista de Dados", "description": JOB_BI}).json()["job"]

    first = client.post("/applications", json={"job_id": applied_job["id"]}).json()
    client.patch(f"/applications/{first['id']}", json={"status": "entrevista"})
    client.post("/applications", json={"company": "Beta", "role": "Dev", "channel": "Gupy"})

    d = client.get("/dashboard").json()
    assert (d["total_resumes"], d["total_jobs"], d["total_applications"]) == (2, 2, 2)
    assert d["sent_last_7_days"] == 2
    assert d["response_rate"] == 50.0 and d["interview_rate"] == 50.0
    assert {s["key"]: s["count"] for s in d["by_status"]} == {
        "enviado": 1, "em_analise": 0, "entrevista": 1, "oferta": 0, "recusado": 0, "sem_resposta": 0,
    }
    assert {c["key"] for c in d["by_channel"]} == {"LinkedIn", "Gupy"}
    assert d["by_resume"][0]["name"] in ("BI", "Sem currículo informado")
    assert [j["id"] for j in d["best_unapplied_jobs"]] == [open_job["id"]]
    assert d["average_score"] == first["score"]


def test_dashboard_vazio(client):
    d = client.get("/dashboard").json()
    assert d["total_applications"] == 0 and d["response_rate"] == 0.0 and d["average_score"] is None
    assert d["best_unapplied_jobs"] == [] and d["top_missing_skills"] == []
