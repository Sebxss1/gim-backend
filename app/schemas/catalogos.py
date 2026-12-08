"""Schemas de categorías, unidades, bodegas y existencias por bodega."""
from pydantic import Field

from app.schemas.comun import CamelModel, Numero


class CategoriaCrear(CamelModel):
    nombre: str = Field(min_length=2, max_length=80)


class CategoriaActualizar(CamelModel):
    nombre: str | None = Field(default=None, min_length=2, max_length=80)
    activo: bool | None = None


class CategoriaSalida(CamelModel):
    id: int
    nombre: str
    activo: bool


class UnidadCrear(CamelModel):
    nombre: str = Field(min_length=2, max_length=80)
    abreviatura: str = Field(min_length=1, max_length=10)


class UnidadActualizar(CamelModel):
    nombre: str | None = Field(default=None, min_length=2, max_length=80)
    abreviatura: str | None = Field(default=None, min_length=1, max_length=10)
    activo: bool | None = None


class UnidadSalida(CamelModel):
    id: int
    nombre: str
    abreviatura: str
    activo: bool


class BodegaCrear(CamelModel):
    nombre: str = Field(min_length=2, max_length=80)
    ubicacion: str | None = Field(default=None, max_length=160)


class BodegaActualizar(CamelModel):
    nombre: str | None = Field(default=None, min_length=2, max_length=80)
    ubicacion: str | None = Field(default=None, max_length=160)
    activo: bool | None = None


class BodegaSalida(CamelModel):
    id: int
    nombre: str
    ubicacion: str | None
    activo: bool


class ExistenciaBodegaSalida(CamelModel):
    """Fila de GET /bodegas/{id}/existencias (lee la entidad Existencia)."""

    producto_id: int
    sku: str
    nombre: str
    cantidad: Numero
