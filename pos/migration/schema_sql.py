"""Write the database schema (CREATE TABLE statements) to pos/schema.sql.

    python -m migration.schema_sql

The ORM models are the single source of truth. This file is for people who
want to read the schema without reading Python. A test checks it is current.
"""
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.schema import CreateIndex, CreateTable

from app.models import Base

SCHEMA_FILE = Path(__file__).resolve().parent.parent / "schema.sql"


def schema_sql() -> str:
    engine = create_engine("sqlite://")
    parts = ["-- Generated from app/models.py by `python -m migration.schema_sql`.",
             "-- Do not edit by hand. Dialect: SQLite.", ""]
    for table in Base.metadata.sorted_tables:
        ddl = str(CreateTable(table).compile(engine)).strip()
        parts.append("\n".join(line.rstrip() for line in ddl.splitlines()) + ";\n")
        for index in sorted(table.indexes, key=lambda i: i.name):
            parts.append(str(CreateIndex(index).compile(engine)).strip() + ";\n")
    return "\n".join(parts)


if __name__ == "__main__":
    SCHEMA_FILE.write_text(schema_sql(), encoding="utf-8")
    print(f"Wrote {SCHEMA_FILE}")
