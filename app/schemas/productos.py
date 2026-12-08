"""Schemas de productos."""
from decimal import Decimal

from pydantic import Field

from app.schemas.comun import CamelModel, Numero


class ProductoCrear(CamelModel):
    sku: str = Field(min_length=1, max_length=40)
    nombre: str = Field(min_length=2, max_length=120)
    descripcion: str | None = Field(default=None, max_length=255)
    categoria_id: int
    unidad_id: int
    precio_venta: Decimal = Field(default=Decimal(0), ge=0)
    stock_minimo: Decimal = Field(default=Decimal(0), ge=0)


class ProductoActualizar(CamelModel):
    sku: str | None = Field(default=None, min_length=1, max_length=40)
    nombre: str | None = Field(default=None, min_length=2, max_length=120)
    descripcion: str | None = Field(default=None, max_length=255)
    categoria_id: int | None = None
    unidad_id: int | None = None
    precio_venta: Decimal | None = Field(default=None, ge=0)
    stock_minimo: Decimal | None = Field(default=None, ge=0)
    activo: bool | None = None


class ExistenciaProductoSalida(CamelModel):
    bodega_id: int
    bodega_nombre: str
    cantidad: Numero


class ProductoSalida(CamelModel):
    id: int
    sku: str
    nombre: str
    descripcion: str | None
    categoria_id: int
    unidad_id: int
    costo_promedio: Numero
    precio_venta: Numero
    stock_minimo: Numero
    activo: bool


class ProductoResumen(ProductoSalida):
    stock_total: Numero


class ProductoDetalle(ProductoResumen):
    existencias: list[ExistenciaProductoSalida]
