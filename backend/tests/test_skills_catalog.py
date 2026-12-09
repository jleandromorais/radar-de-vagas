from app.main import app
from app.routers.skills import get_discoverer
from app.services.skill_catalog import DiscoveredSkillItem


class FakeDiscoverer:
    def discover(self, *, jobs, existing_skills, categories, limit):
        return [
            DiscoveredSkillItem(name="Power Apps", category="Dados e BI", aliases=["power apps", "powerapps"]),
            DiscoveredSkillItem(name="Python", category="Back-end", aliases=["python"]),  # já existe, deve ser filtrada
        ]


JOB_CUSTOM = """Desenvolvedor Low-Code e Automação
Buscamos profissional com vivência em Power Apps, SharePoint e automações usando n8n e Supabase.
Atividades: construir aplicativos em Power Apps, integrar fluxos no n8n e manter bases no Supabase.
Experiência prévia com Python é um diferencial."""

RESUME_CUSTOM = """João Pereira
joao@email.com | (81) 98888-0000 | linkedin.com/in/joao
Resumo profissional
Especialista em automação com Power Apps, n8n e Supabase.
Experiência profissional
Empresa Y — Analista de Automação (2022 - atual)
- Criei 10 fluxos no n8n e 5 aplicativos em Power Apps com ganho de 35% de produtividade.
Formação
Sistemas de Informação
Habilidades
Power Apps, n8n, Supabase, Python
"""


def test_seed_and_crud_skills(client):
    res = client.get("/skills")
    assert res.status_code == 200
    initial = res.json()
    assert len(initial) >= 40
    assert any(item["name"] == "Power BI" and item["source"] == "seed" for item in initial)

    cats = client.get("/skills/categories")
    assert cats.status_code == 200
    assert "Dados e BI" in cats.json()
    assert "Outros" in cats.json()

    created = client.post(
        "/skills",
        json={"name": "Power Apps", "category": "Dados e BI", "aliases": ["PowerApps", "power apps"]},
    )
    assert created.status_code == 201
    skill = created.json()
    assert skill["name"] == "Power Apps"
    assert skill["aliases"] == ["power apps", "powerapps"]
    assert skill["source"] == "manual"

    dup = client.post("/skills", json={"name": "power apps", "category": "Outros"})
    assert dup.status_code == 409

    patched = client.patch(
        f"/skills/{skill['id']}",
        json={"category": "Métodos e gestão", "aliases": ["powerapps", "ms power apps"]},
    )
    assert patched.status_code == 200
    assert patched.json()["category"] == "Métodos e gestão"
    assert "ms power apps" in patched.json()["aliases"]

    deleted = client.delete(f"/skills/{skill['id']}")
    assert deleted.status_code == 204
    assert client.delete(f"/skills/{skill['id']}").status_code == 404


def test_new_skill_updates_ats_on_reanalyze_all(client):
    client.post("/resumes/text", json={"name": "Meu CV", "text": RESUME_CUSTOM})
    job = client.post(
        "/jobs/manual",
        json={"title": "Dev Automação", "company": "Acme", "description": JOB_CUSTOM},
    ).json()
    job_id = job["job"]["id"]

    matched_before = {s["name"] for s in job["analyses"][0]["details"]["skills"]["matched"]}
    assert "Supabase" not in matched_before

    assert (
        client.post("/skills", json={"name": "Supabase", "category": "Back-end", "aliases": ["supabase"]}).status_code
        == 201
    )

    reanalyzed = client.post("/jobs/reanalyze-all")
    assert reanalyzed.status_code == 200
    assert reanalyzed.json() == {"jobs_reanalyzed": 1, "resumes_count": 1}

    updated = client.get(f"/jobs/{job_id}").json()
    matched_after = {s["name"] for s in updated["analyses"][0]["details"]["skills"]["matched"]}
    assert "Supabase" in matched_after


def test_suggestions_and_dismiss(client):
    client.post("/resumes/text", json={"name": "Meu CV", "text": RESUME_CUSTOM})
    job = client.post(
        "/jobs/manual",
        json={"title": "Dev Automação", "company": "Acme", "description": JOB_CUSTOM},
    ).json()
    job_id = job["job"]["id"]

    suggestions = client.get(f"/skills/suggestions?job_id={job_id}").json()
    terms = [s["term"] for s in suggestions]
    assert "supabase" in terms

    assert client.post("/skills/dismiss", json={"term": "supabase"}).status_code == 204
    after_dismiss = [s["term"] for s in client.get(f"/skills/suggestions?job_id={job_id}").json()]
    assert "supabase" not in after_dismiss


def test_discover_skills_with_ai_filters_existing(client):
    client.post("/resumes/text", json={"name": "Meu CV", "text": RESUME_CUSTOM})
    client.post(
        "/jobs/manual",
        json={"title": "Dev Automação", "company": "Acme", "description": JOB_CUSTOM},
    )

    app.dependency_overrides[get_discoverer] = lambda: FakeDiscoverer()
    try:
        res = client.post("/skills/discover-ai")
        assert res.status_code == 200
        items = res.json()
        names = [item["suggested_name"] for item in items]
        assert "Power Apps" in names
        assert "Python" not in names  # já existe no seed
        assert items[0]["source"] == "ai"
    finally:
        app.dependency_overrides.pop(get_discoverer, None)
