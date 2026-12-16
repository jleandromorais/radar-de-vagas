"""Configurações centralizadas da aplicação (lidas do ambiente / .env)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(override=True)

DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"


@dataclass(frozen=True)
class Settings:
    database_url: str
    frontend_origins: list[str]
    min_text_length: int = 50
    max_file_bytes: int = 5 * 1024 * 1024


def load_settings() -> Settings:
    origins = os.getenv("FRONTEND_ORIGIN", "http://localhost:3000")
    return Settings(
        database_url=os.getenv("DATABASE_URL", f"sqlite:///{DATA_DIR / 'app.db'}"),
        frontend_origins=[o.strip().rstrip("/") for o in origins.split(",") if o.strip()],
    )


def access_password() -> str:
    """Senha de acesso ao site (APP_PASSWORD). Vazia = sem senha, como no uso local."""
    return os.getenv("APP_PASSWORD", "").strip()


settings = load_settings()
