"""Fixtures comunes: SQLite en memoria, cliente de prueba y datos base.

El código real usa PostgreSQL; aquí se usa SQLite en memoria (misma ORM y mismos
servicios) para que las pruebas corran sin servidor de base de datos.
"""
import os

# Debe definirse ANTES de importar la app (main.py exige JWT_SECRET).
os.environ["JWT_SECRET"] = "secreto-solo-para-pruebas-gim-2026-ok"
# El cliente sustituye get_db por SQLite. Esta URL solo permite importar la app.
os.environ["DATABASE_URL"] = "postgresql://localhost/gim_pruebas"
# Las pruebas usan un costo de bcrypt bajo para correr rápido (producción: 12).
os.environ["BCRYPT_ROUNDS"] = "4"

from decimal import Decimal
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401  (registra las tablas)
from app.database import Base, get_db
from app.main import app
from app.models.catalogo import Bodega, Categoria, Unidad
from app.models.producto import Producto
from app.models.proveedor import Proveedor
from app.models.usuario import Usuario
from app.security import hash_clave

engine_prueba = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
SesionPrueba = sessionmaker(bind=engine_prueba, autoflush=False, expire_on_commit=False)


@pytest.fixture()
def db():
    Base.metadata.create_all(engine_prueba)
    sesion = SesionPrueba()
    yield sesion
    sesion.close()
    Base.metadata.drop_all(engine_prueba)


@pytest.fixture()
def client(db):
    def override_get_db():
        # Igual que get_db real: cerrar siempre (rollback si no hubo commit).
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as cliente:
        yield cliente
    app.dependency_overrides.clear()


def _usuario(db, nombre, correo, clave, rol) -> Usuario:
    usuario = Usuario(
        nombre=nombre, correo=correo, clave_hash=hash_clave(clave), rol=rol
    )
    db.add(usuario)
    db.commit()
    db.refresh(usuario)
    return usuario


@pytest.fixture()
def admin(db):
    return _usuario(db, "Admin", "admin@gim.com", "Admin1234", "administrador")


@pytest.fixture()
def bodeguero(db):
    return _usuario(db, "Bodeguero", "bodeguero@gim.com", "Bodega1234", "bodeguero")


@pytest.fixture()
def consulta(db):
    return _usuario(db, "Consulta", "consulta@gim.com", "Consulta1234", "consulta")


@pytest.fixture()
def tokens(client, admin, bodeguero, consulta):
    salida = {}
    for rol, correo, clave in (
        ("administrador", "admin@gim.com", "Admin1234"),
        ("bodeguero", "bodeguero@gim.com", "Bodega1234"),
        ("consulta", "consulta@gim.com", "Consulta1234"),
    ):
        respuesta = client.post("/auth/login", json={"correo": correo, "clave": clave})
        assert respuesta.status_code == 200, respuesta.text
        salida[rol] = respuesta.json()["accessToken"]
    return salida


def cabecera(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def datos(db):
    """Catálogos, dos productos, dos bodegas y un proveedor de ejemplo."""
    categoria = Categoria(nombre="Herramientas")
    categoria2 = Categoria(nombre="Insumos")
    unidad = Unidad(nombre="Unidad", abreviatura="und")
    bodega = Bodega(nombre="Principal")
    bodega2 = Bodega(nombre="Secundaria")
    db.add_all([categoria, categoria2, unidad, bodega, bodega2])
    db.flush()
    producto = Producto(
        sku="SKU-001", nombre="Martillo", categoria_id=categoria.id,
        unidad_id=unidad.id, precio_venta=Decimal("25.00"), stock_minimo=Decimal("5"),
    )
    producto2 = Producto(
        sku="SKU-002", nombre="Guantes", categoria_id=categoria2.id,
        unidad_id=unidad.id, precio_venta=Decimal("8.00"), stock_minimo=Decimal("0"),
    )
    proveedor = Proveedor(nombre="Distribuidora Andina", nit="900123456-1")
    db.add_all([producto, producto2, proveedor])
    db.commit()
    return SimpleNamespace(
        categoria=categoria, categoria2=categoria2, unidad=unidad,
        bodega=bodega, bodega2=bodega2, producto=producto, producto2=producto2,
        proveedor=proveedor,
    )


def linea(producto_id: int, cantidad, costo=None) -> dict:
    cuerpo = {"productoId": producto_id, "cantidad": cantidad}
    if costo is not None:
        cuerpo["costoUnitario"] = costo
    return cuerpo


def post_entrada(client, token, datos, lineas, confirmar=True, bodega_id=None):
    cuerpo = {
        "proveedorId": datos.proveedor.id,
        "bodegaId": bodega_id or datos.bodega.id,
        "documento": "FACT-1",
        "confirmar": confirmar,
        "lineas": lineas,
    }
    return client.post("/entradas", json=cuerpo, headers=cabecera(token))


def post_salida(client, token, datos, lineas, motivo="venta", bodega_id=None):
    cuerpo = {
        "bodegaId": bodega_id or datos.bodega.id,
        "motivo": motivo,
        "documento": "DOC-1",
        "lineas": lineas,
    }
    return client.post("/salidas", json=cuerpo, headers=cabecera(token))
