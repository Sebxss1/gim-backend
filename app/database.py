"""Conexión a PostgreSQL con SQLAlchemy síncrono y Psycopg."""
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app import config


class Base(DeclarativeBase):
    """Base declarativa de todos los modelos."""


def url_postgresql():
    if not config.DATABASE_URL:
        raise RuntimeError("Configura DATABASE_URL en el archivo .env.")
    url = make_url(config.DATABASE_URL)
    if url.drivername not in ("postgresql", "postgresql+psycopg"):
        raise RuntimeError("DATABASE_URL debe ser una conexión de PostgreSQL.")
    return url.set(drivername="postgresql+psycopg")


engine = create_engine(url_postgresql(), pool_pre_ping=True)
# Cada petición cierra su sesión (get_db), por lo que no quedan objetos
# viejos entre peticiones; dentro de la misma petición los services hacen
# commit + refresh antes de devolver.
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db():
    """Dependencia de FastAPI: una sesión por petición, siempre se cierra."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
