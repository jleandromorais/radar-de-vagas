"""Schemas de entrada e saída para currículos."""
from datetime import datetime

from sqlmodel import SQLModel


class ResumeText(SQLModel):
    name: str
    text: str


class ResumeRead(SQLModel):
    id: int
    name: str
    filename: str | None
    created_at: datetime
    word_count: int
    preview: str
