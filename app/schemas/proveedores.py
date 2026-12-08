"""Schemas de proveedores y asociación producto-proveedor."""
from decimal import Decimal

from pydantic import Field

from app.schemas.comun import CamelModel, Numero


class ProveedorCrear(CamelModel):
    nombre: str = Field(min_length=2, max_length=120)
    nit: str = Field(min_length=3, max_length=30)
    contacto: str | None = Field(default=None, max_length=120)
    telefono: str | None = Field(default=None, max_length=30)
    correo: str | None = Field(default=None, max_length=160)


class ProveedorActualizar(CamelModel):
    nombre: str | None = Field(default=None, min_length=2, max_length=120)
    nit: str | None = Field(default=None, min_length=3, max_length=30)
    contacto: str | None = Field(default=None, max_length=120)
    telefono: str | None = Field(default=None, max_length=30)
    correo: str | None = Field(default=None, max_length=160)
    activo: bool | None = None


class ProveedorSalida(CamelModel):
    id: int
    nombre: str
    nit: str
    contacto: str | None
    telefono: str | None
    correo: str | None
    activo: bool


class AsociacionCrear(CamelModel):
    producto_id: int
    costo_referencia: Decimal = Field(default=Decimal(0), ge=0)


class AsociacionSalida(CamelModel):
    producto_id: int
    producto_sku: str
    producto_nombre: str
    costo_referencia: Numero


class ProveedorDetalle(ProveedorSalida):
    productos: list[AsociacionSalida]
