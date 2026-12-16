"""Copia todos os dados do SQLite local (backend/data/app.db) para um Postgres (ex.: Neon).

Uso, dentro da pasta backend:
    .venv\\Scripts\\python scripts\\copy_to_postgres.py "postgresql://usuario:senha@host/banco?sslmode=require"

O banco de destino é zerado antes da cópia, então rode só na primeira vez (ou quando quiser
substituir os dados da nuvem pelos do computador). O SQLite local não é alterado.
"""
from __future__ import annotations

import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import MetaData, func, insert, select, text  # noqa: E402
from sqlmodel import SQLModel  # noqa: E402

from app import models  # noqa: E402, F401  (registra as tabelas)
from app.core.config import DATA_DIR  # noqa: E402
from app.core.database import build_engine  # noqa: E402

BATCH = 500


def _with_utc(row: dict) -> dict:
    """O SQLite guarda datas sem fuso; o app sempre gravou em UTC, então marca como UTC para o Postgres."""
    return {
        key: value.replace(tzinfo=UTC) if isinstance(value, datetime) and value.tzinfo is None else value
        for key, value in row.items()
    }


def copy(target_url: str, source_path: Path = DATA_DIR / "app.db") -> None:
    if not source_path.exists():
        sys.exit(f"Banco local não encontrado: {source_path}")
    source = build_engine(f"sqlite:///{source_path}")
    target = build_engine(target_url)

    SQLModel.metadata.create_all(target)
    source_meta = MetaData()
    source_meta.reflect(source)
    tables = SQLModel.metadata.sorted_tables

    with target.begin() as dst:
        for table in reversed(tables):
            dst.execute(table.delete())

        for table in tables:
            if table.name not in source_meta.tables:
                print(f"  {table.name}: não existe no banco local, pulando")
                continue
            source_table = source_meta.tables[table.name]
            columns = [source_table.c[c.name] for c in table.columns if c.name in source_table.c]
            with source.connect() as src:
                rows = [_with_utc(dict(r._mapping)) for r in src.execute(select(*columns))]
            for start in range(0, len(rows), BATCH):
                dst.execute(insert(table), rows[start : start + BATCH])
            print(f"  {table.name}: {len(rows)} linhas")

            # Ajusta o contador de ids do Postgres para continuar depois do maior id copiado.
            if "id" in table.columns and rows:
                max_id = dst.execute(select(func.max(table.c.id))).scalar()
                dst.execute(
                    text("SELECT setval(pg_get_serial_sequence(:t, 'id'), :v)"),
                    {"t": f'"{table.name}"', "v": max_id},
                )
    print("Cópia concluída.")


if __name__ == "__main__":
    if len(sys.argv) != 2 or not sys.argv[1].startswith("postgres"):
        sys.exit(__doc__)
    copy(sys.argv[1])
