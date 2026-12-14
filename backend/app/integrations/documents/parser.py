"""Extrai texto de currículos em PDF, DOCX ou TXT."""
import re
from io import BytesIO
from pathlib import Path

SUPPORTED = {".pdf", ".docx", ".txt", ".md"}


def clean_text(text: str) -> str:
    text = text.replace("\r", "\n").replace(" ", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text)
    return text.strip()


def extract_text(filename: str, data: bytes) -> str:
    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED:
        raise ValueError(f"Formato {ext or '?'} não suportado. Use PDF, DOCX ou TXT.")

    if ext == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(BytesIO(data))
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
    elif ext == ".docx":
        from docx import Document

        doc = Document(BytesIO(data))
        parts = [p.text for p in doc.paragraphs]
        for table in doc.tables:
            for row in table.rows:
                parts.append(" | ".join(cell.text for cell in row.cells))
        text = "\n".join(parts)
    else:
        text = data.decode("utf-8", errors="ignore")

    text = clean_text(text)
    if len(text) < 50:
        raise ValueError(
            "Não consegui ler texto do arquivo. Se for um PDF escaneado (imagem), "
            "exporte o currículo como PDF de texto ou DOCX."
        )
    return text
