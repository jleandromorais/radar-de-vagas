import os
import tempfile
from pathlib import Path

import pytest

_TMP = Path(tempfile.mkdtemp())
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP / 'test.db'}"

from fastapi.testclient import TestClient  # noqa: E402
from sqlmodel import SQLModel  # noqa: E402

from app.core.database import engine  # noqa: E402
from app.main import app  # noqa: E402

JOB_BI = """Analista de BI Pleno
Buscamos Analista de BI para criar dashboards em Power BI, escrever medidas DAX e tratar dados
com Power Query. Requisitos: SQL avançado (SQL Server), modelagem dimensional, Excel avançado,
Python com Pandas é um diferencial. Experiência de 3 anos com indicadores financeiros e
indicadores comerciais. Inglês intermediário. Boa comunicação com as áreas de negócio.
Atividades: construir dashboards de indicadores financeiros, automatizar relatórios,
garantir a qualidade dos dados e apoiar as áreas de negócio na tomada de decisão."""

RESUME_BI = """Leandro Silva
leandro@email.com | (81) 99999-1234 | linkedin.com/in/leandro
Resumo profissional
Analista de BI com experiência em Power BI, DAX, Power Query e SQL Server. Crio dashboards de
indicadores financeiros e comerciais para as áreas de negócio.
Experiência profissional
Empresa X — Analista de Dados (2021 - atual)
- Criei 15 dashboards em Power BI que reduziram em 40% o tempo de fechamento.
- Modelagem dimensional (modelo estrela) e automação de relatórios em Excel e Python (Pandas).
- Garanti a qualidade dos dados de 3 sistemas, atendendo 200 usuarios.
Formação
Bacharelado em Sistemas de Informação
Habilidades
Power BI, DAX, Power Query, SQL, Excel, Python, Pandas, comunicação
Idiomas
Inglês intermediário
"""

RESUME_FRONT = """Maria Souza
maria@email.com
Experiência
Desenvolvedora front-end com React, Next.js, TypeScript, HTML e CSS. Criação de interfaces web.
Formação
Ciência da Computação
"""


@pytest.fixture()
def client():
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    with TestClient(app) as c:
        yield c
