"""Schemas de salidas (despachos)."""
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import Field

from app.schemas.comun import CamelModel, Numero

MotivoSalida = Literal["venta", "consumo", "merma", "devolucion_proveedor"]


class LineaSalidaCrear(CamelModel):
    producto_id: int
    cantidad: Decimal = Field(gt=0)


class SalidaCrear(CamelModel):
    bodega_id: int
    motivo: MotivoSalida
    documento: str | None = Field(default=None, max_length=60)
    lineas: list[LineaSalidaCrear] = Field(min_length=1)


class LineaSalidaSalida(CamelModel):
    id: int
    producto_id: int
    producto_nombre: str
    cantidad: Numero
    costo_unitario: Numero


class SalidaResumen(CamelModel):
    id: int
    bodega_id: int
    usuario_id: int
    fecha: datetime
    motivo: str
    documento: str | None
    estado: str
    total: Numero
    motivo_anulacion: str | None
    anulada_por: int | None
    anulada_en: datetime | None


class SalidaDetalle(SalidaResumen):
    lineas: list[LineaSalidaSalida]
