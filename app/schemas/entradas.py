"""Schemas de entradas (compras)."""
from datetime import datetime
from decimal import Decimal

from pydantic import Field

from app.schemas.comun import CamelModel, Numero


class LineaEntradaCrear(CamelModel):
    producto_id: int
    cantidad: Decimal = Field(gt=0)
    costo_unitario: Decimal = Field(ge=0)


class EntradaCrear(CamelModel):
    proveedor_id: int
    bodega_id: int
    documento: str | None = Field(default=None, max_length=60)
    lineas: list[LineaEntradaCrear] = Field(min_length=1)
    confirmar: bool = True


class LineaEntradaSalida(CamelModel):
    id: int
    producto_id: int
    producto_nombre: str
    cantidad: Numero
    costo_unitario: Numero


class EntradaResumen(CamelModel):
    id: int
    proveedor_id: int
    bodega_id: int
    usuario_id: int
    fecha: datetime
    documento: str | None
    estado: str
    total: Numero
    motivo_anulacion: str | None
    anulada_por: int | None
    anulada_en: datetime | None


class EntradaDetalle(EntradaResumen):
    lineas: list[LineaEntradaSalida]
