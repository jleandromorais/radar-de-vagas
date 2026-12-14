"""Conexão SQLite/SQLModel, inicialização de tabelas e migrações seguras."""
from __future__ import annotations

import os

from sqlalchemy import text
from sqlmodel import Session, SQLModel, create_engine

from app.core.config import DATA_DIR

DATA_DIR.mkdir(exist_ok=True)
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{DATA_DIR / 'app.db'}")
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})


def _ensure_sqlite_columns() -> None:
    """Garante colunas adicionadas em evoluções sem perder o banco SQLite existente."""
    with engine.begin() as conn:
        cols = {row[1] for row in conn.execute(text("PRAGMA table_info(job)"))}
        if cols and "favorite" not in cols:
            conn.execute(text("ALTER TABLE job ADD COLUMN favorite BOOLEAN NOT NULL DEFAULT 0"))


def init_db() -> None:
    from app import models  # noqa: F401  (registra as tabelas)
    from app.services.skill_catalog import ensure_skills_seeded

    DATA_DIR.mkdir(exist_ok=True)
    SQLModel.metadata.create_all(engine)
    _ensure_sqlite_columns()
    with Session(engine) as session:
        ensure_skills_seeded(session)


def get_session():
    with Session(engine) as session:
        yield session
