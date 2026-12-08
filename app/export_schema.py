"""Genera sql/schema.sql desde los modelos: python -m app.export_schema

Compila el esquema con el dialecto de PostgreSQL sin conectarse a la base.
"""
from pathlib import Path

from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex, CreateTable

from app.database import Base
import app.models  # noqa: F401  (registra todas las tablas en Base)

ENCABEZADO = """-- Esquema de la base de datos GIM (PostgreSQL).
-- Generado automáticamente desde los modelos SQLAlchemy con:
--   python -m app.export_schema
-- No editar a mano: regenerar cuando cambien los modelos.
"""


def main() -> None:
    dialecto = postgresql.dialect()
    partes = [ENCABEZADO]
    for tabla in Base.metadata.sorted_tables:
        ddl = str(CreateTable(tabla).compile(dialect=dialecto)).strip()
        partes.append(ddl + ";\n")
        # Los índices (incluidos los de claves foráneas) van aparte.
        for indice in sorted(tabla.indexes, key=lambda i: i.name or ""):
            partes.append(str(CreateIndex(indice).compile(dialect=dialecto)).strip() + ";\n")
    destino = Path(__file__).resolve().parent.parent / "sql" / "schema.sql"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text("\n".join(partes), encoding="utf-8")
    print(f"Esquema generado en {destino} ({len(Base.metadata.sorted_tables)} tablas).")


if __name__ == "__main__":
    main()
