"""Schemas de reportes (panel, alertas, existencias, movimientos, rotación)."""
from datetime import date

from app.schemas.comun import CamelModel, Numero
from app.schemas.movimientos import MovimientoSalida


class PanelSalida(CamelModel):
    productos_activos: int
    valor_inventario: Numero
    productos_bajo_minimo: int
    movimientos_hoy: int
    ultimos_movimientos: list[MovimientoSalida]


class AlertaSalida(CamelModel):
    producto_id: int
    sku: str
    nombre: str
    stock_total: Numero
    stock_minimo: Numero


class ItemExistencia(CamelModel):
    producto_id: int
    sku: str
    nombre: str
    cantidad: Numero
    costo_promedio: Numero
    valor: Numero


class GrupoExistencias(CamelModel):
    id: int
    nombre: str
    valor: Numero
    productos: list[ItemExistencia]


class ReporteExistencias(CamelModel):
    agrupar_por: str
    grupos: list[GrupoExistencias]
    total_general: Numero


class TotalesGrupo(CamelModel):
    movimientos: int
    cantidad_total: Numero
    valor_total: Numero


class ReporteMovimientos(CamelModel):
    desde: date | None
    hasta: date | None
    entradas: TotalesGrupo
    salidas: TotalesGrupo
    traslados: TotalesGrupo
    ajustes: TotalesGrupo


class ItemRotacion(CamelModel):
    producto_id: int
    sku: str
    nombre: str
    cantidad_despachada: Numero


class ReporteRotacion(CamelModel):
    desde: date | None
    hasta: date | None
    mayor_rotacion: list[ItemRotacion]
    menor_rotacion: list[ItemRotacion]
