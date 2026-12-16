"""Conexão com o banco (SQLite no computador, Postgres na nuvem), criação das tabelas e migrações seguras."""
from __future__ import annotations

import os

from sqlalchemy import inspect, text
from sqlmodel import Session, SQLModel, create_engine

from app.core.config import DATA_DIR


def normalize_database_url(url: str) -> str:
    """Usa o driver psycopg 3 nas URLs de Postgres (Neon, Render e afins dão `postgres://` ou `postgresql://`)."""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


def build_engine(url: str):
    url = normalize_database_url(url)
    if url.startswith("sqlite"):
        return create_engine(url, connect_args={"check_same_thread": False})
    # pool_pre_ping: bancos gratuitos fecham conexões paradas; testa antes de usar.
    return create_engine(url, pool_pre_ping=True, pool_recycle=300)


DATA_DIR.mkdir(exist_ok=True)
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{DATA_DIR / 'app.db'}")
engine = build_engine(DATABASE_URL)


def _ensure_columns() -> None:
    """Garante colunas adicionadas em evoluções sem perder um banco já existente."""
    columns = {col["name"] for col in inspect(engine).get_columns("job")}
    if columns and "favorite" not in columns:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE job ADD COLUMN favorite BOOLEAN NOT NULL DEFAULT FALSE"))


def init_db() -> None:
    from app import models  # noqa: F401  (registra as tabelas)
    from app.services.skill_catalog import ensure_skills_seeded

    SQLModel.metadata.create_all(engine)
    _ensure_columns()
    with Session(engine) as session:
        ensure_skills_seeded(session)


def get_session():
    with Session(engine) as session:
        yield session
