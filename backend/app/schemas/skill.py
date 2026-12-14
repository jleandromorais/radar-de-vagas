"""Schemas do catálogo dinâmico de habilidades."""
from datetime import datetime
from typing import Literal

from sqlmodel import Field, SQLModel


class SkillCreate(SQLModel):
    name: str = Field(min_length=1, max_length=80)
    category: str = "Outros"
    aliases: list[str] = Field(default_factory=list)
    source: Literal["manual", "discovered", "ai"] = "manual"


class SkillUpdate(SQLModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    category: str | None = None
    aliases: list[str] | None = None


class SkillRead(SQLModel):
    id: int
    name: str
    category: str
    aliases: list[str]
    source: str
    created_at: datetime


class SkillSuggestion(SQLModel):
    term: str
    suggested_name: str
    category: str
    aliases: list[str]
    jobs_count: int
    sample_jobs: list[str]
    source: Literal["ats", "ai"] = "ats"


class DismissTermInput(SQLModel):
    term: str = Field(min_length=1, max_length=100)
