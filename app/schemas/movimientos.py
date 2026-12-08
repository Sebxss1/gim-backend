"""Schemas de movimientos, kardex, traslados, conteos y auditoría."""
from datetime import datetime
from decimal import Decimal

from pydantic import Field

from app.schemas.comun import CamelModel, Numero


class MovimientoSalida(CamelModel):
    id: int
    producto_id: int
    bodega_id: int
    tipo: str
    cantidad: Numero
    costo_unitario: Numero | None
    saldo_bodega: Numero
    saldo_total: Numero
    fecha: datetime
    usuario_id: int
    documento_tipo: str | None
    documento_id: int | None
    observacion: str | None


class KardexSalida(CamelModel):
    producto_id: int
    sku: str
    nombre: str
    bodega_id: int | None
    saldo_inicial: Numero
    movimientos: list[MovimientoSalida]
    saldo_final: Numero


class TrasladoCrear(CamelModel):
    producto_id: int
    bodega_origen_id: int
    bodega_destino_id: int
    cantidad: Decimal = Field(gt=0)
    observacion: str | None = Field(default=None, max_length=255)


class TrasladoSalida(CamelModel):
    id: int
    producto_id: int
    bodega_origen_id: int
    bodega_destino_id: int
    cantidad: Numero
    usuario_id: int
    fecha: datetime
    observacion: str | None


class LineaConteoCrear(CamelModel):
    producto_id: int
    cantidad_contada: Decimal = Field(ge=0)


class ConteoCrear(CamelModel):
    bodega_id: int
    lineas: list[LineaConteoCrear] = Field(min_length=1)


class LineaConteoSalida(CamelModel):
    id: int
    producto_id: int
    producto_nombre: str
    cantidad_sistema: Numero
    cantidad_contada: Numero
    diferencia: Numero


class ConteoResumen(CamelModel):
    id: int
    bodega_id: int
    usuario_id: int
    fecha: datetime
    estado: str
    aprobado_por: int | None
    aprobado_en: datetime | None
    motivo_ajuste: str | None


class ConteoDetalle(ConteoResumen):
    lineas: list[LineaConteoSalida]


class AuditoriaSalida(CamelModel):
    id: int
    usuario_id: int | None
    accion: str
    detalle: str
    fecha: datetime
