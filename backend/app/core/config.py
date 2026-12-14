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
    frontend_origin: str
    min_text_length: int = 50
    max_file_bytes: int = 5 * 1024 * 1024


def load_settings() -> Settings:
    return Settings(
        database_url=os.getenv("DATABASE_URL", f"sqlite:///{DATA_DIR / 'app.db'}"),
        frontend_origin=os.getenv("FRONTEND_ORIGIN", "http://localhost:3000"),
    )


settings = load_settings()
