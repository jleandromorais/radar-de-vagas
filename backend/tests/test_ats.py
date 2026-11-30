from app.services import ats
from tests.conftest import JOB_BI, RESUME_BI, RESUME_FRONT


def test_normalize_remove_acentos():
    assert ats.normalize("  Comunicação   AVANÇADA ") == "comunicacao avancada"


def test_find_skills_com_variacoes():
    text = ats.normalize("Uso power-bi, Node JS e c# no dia a dia")
    found = ats.find_skills(text, ats._squash(text))
    assert {"Power BI", "Node.js", "C#/.NET"} <= set(found)


def test_curriculo_aderente_tem_nota_alta():
    r = ats.analyze(JOB_BI, RESUME_BI, "Analista de BI")
    assert r["score"] >= 70, r["components"]
    assert r["verdict"]["level"] in ("bom", "excelente")
    assert "Power BI" in [s["name"] for s in r["skills"]["matched"]]


def test_curriculo_de_outra_area_tem_nota_baixa_e_sugestoes():
    r = ats.analyze(JOB_BI, RESUME_FRONT, "Analista de BI")
    assert r["score"] < 45, r["components"]
    missing = [s["name"] for s in r["skills"]["missing"]]
    assert "Power BI" in missing and "SQL" in missing
    sections = {s["section"] for s in r["suggestions"]}
    assert {"Habilidades", "Resumo profissional", "Idiomas"} <= sections
    assert r["suggestions"][0]["priority"] == "alta"


def test_rank_resumes_recomenda_o_melhor():
    ranked = ats.rank_resumes(JOB_BI, [(1, "Front", RESUME_FRONT), (2, "BI", RESUME_BI)], "Analista de BI")
    assert ranked[0]["resume_id"] == 2


def test_anos_de_experiencia():
    assert ats.required_years(ats.normalize(JOB_BI)) == 3
    assert ats.estimated_resume_years(ats.normalize("Empresa (2019 - 2023)")) == 4


def test_vaga_sem_skills_do_dicionario_redistribui_peso():
    r = ats.analyze("Vaga para atendente de loja, atendimento ao cliente e caixa. " * 3, RESUME_BI)
    assert "skills" not in r["weights"]
    assert sum(r["weights"].values()) == 100
