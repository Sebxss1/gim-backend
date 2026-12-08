"""Reportes: panel, alertas, existencias, movimientos y rotación."""
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.exceptions import ValidacionError
from app.models.movimiento import Movimiento
from app.models.producto import Existencia, Producto
from app.schemas.movimientos import MovimientoSalida
from app.schemas.reportes import (
    AlertaSalida,
    GrupoExistencias,
    ItemExistencia,
    ItemRotacion,
    PanelSalida,
    ReporteExistencias,
    ReporteMovimientos,
    ReporteRotacion,
    TotalesGrupo,
)
from app.services.productos import stock_por_producto
from app.tiempo import ahora, limites_fecha


def panel(db: Session) -> PanelSalida:
    productos_activos = db.scalar(
        select(func.count(Producto.id)).where(Producto.activo.is_(True))
    )
    valor_inventario = db.scalar(
        select(
            func.coalesce(func.sum(Existencia.cantidad * Producto.costo_promedio), 0)
        ).join(Producto, Existencia.producto_id == Producto.id)
    )
    stock = stock_por_producto()
    bajo_minimo = db.scalar(
        select(func.count(Producto.id))
        .outerjoin(stock, Producto.id == stock.c.producto_id)
        .where(
            Producto.activo.is_(True),
            func.coalesce(stock.c.stock, 0) <= Producto.stock_minimo,
        )
    )
    inicio_dia = ahora().replace(hour=0, minute=0, second=0, microsecond=0)
    movimientos_hoy = db.scalar(
        select(func.count(Movimiento.id)).where(
            Movimiento.fecha >= inicio_dia,
            Movimiento.fecha < inicio_dia + timedelta(days=1),
        )
    )
    ultimos = list(
        db.scalars(
            select(Movimiento).order_by(Movimiento.fecha.desc(), Movimiento.id.desc()).limit(5)
        ).all()
    )
    return PanelSalida(
        productos_activos=productos_activos,
        valor_inventario=valor_inventario,
        productos_bajo_minimo=bajo_minimo,
        movimientos_hoy=movimientos_hoy,
        ultimos_movimientos=[MovimientoSalida.model_validate(m) for m in ultimos],
    )


def alertas(db: Session, limite: int, desplazamiento: int) -> list[AlertaSalida]:
    """RN-07: productos activos con stock total <= stock mínimo."""
    stock = stock_por_producto()
    consulta = (
        select(Producto, func.coalesce(stock.c.stock, 0).label("stock_total"))
        .outerjoin(stock, Producto.id == stock.c.producto_id)
        .where(
            Producto.activo.is_(True),
            func.coalesce(stock.c.stock, 0) <= Producto.stock_minimo,
        )
        .order_by(Producto.id)
        .limit(limite)
        .offset(desplazamiento)
    )
    return [
        AlertaSalida(
            producto_id=p.id,
            sku=p.sku,
            nombre=p.nombre,
            stock_total=total,
            stock_minimo=p.stock_minimo,
        )
        for p, total in db.execute(consulta).all()
    ]


def existencias(db: Session, agrupar_por: str) -> ReporteExistencias:
    if agrupar_por not in ("bodega", "categoria"):
        raise ValidacionError("agruparPor debe ser 'bodega' o 'categoria'.")
    consulta = (
        select(Existencia)
        .options(joinedload(Existencia.producto), joinedload(Existencia.bodega))
        .order_by(Existencia.bodega_id, Existencia.producto_id)
    )
    grupos: dict[int, GrupoExistencias] = {}
    total_general = Decimal(0)
    for existencia in db.scalars(consulta).all():
        producto = existencia.producto
        if agrupar_por == "bodega":
            clave, nombre = existencia.bodega_id, existencia.bodega.nombre
        else:
            clave, nombre = producto.categoria_id, producto.categoria.nombre
        valor = existencia.cantidad * producto.costo_promedio
        total_general += valor
        if clave not in grupos:
            grupos[clave] = GrupoExistencias(
                id=clave, nombre=nombre, valor=Decimal(0), productos=[]
            )
        grupo = grupos[clave]
        grupo.valor += valor
        grupo.productos.append(
            ItemExistencia(
                producto_id=producto.id,
                sku=producto.sku,
                nombre=producto.nombre,
                cantidad=existencia.cantidad,
                costo_promedio=producto.costo_promedio,
                valor=valor,
            )
        )
    return ReporteExistencias(
        agrupar_por=agrupar_por, grupos=list(grupos.values()), total_general=total_general
    )


def _totales(
    db: Session, tipos: list[str], inicio, fin
) -> TotalesGrupo:
    consulta = select(
        func.count(Movimiento.id),
        func.coalesce(func.sum(func.abs(Movimiento.cantidad)), 0),
        func.coalesce(func.sum(func.abs(Movimiento.cantidad) * Movimiento.costo_unitario), 0),
    ).where(Movimiento.tipo.in_(tipos))
    if inicio is not None:
        consulta = consulta.where(Movimiento.fecha >= inicio)
    if fin is not None:
        consulta = consulta.where(Movimiento.fecha <= fin)
    conteo, cantidad, valor = db.execute(consulta).one()
    return TotalesGrupo(movimientos=conteo, cantidad_total=cantidad, valor_total=valor)


def reporte_movimientos(
    db: Session, desde: date | None, hasta: date | None
) -> ReporteMovimientos:
    """Totales del período. Traslados cuenta solo traslado_salida para no duplicar."""
    inicio, fin = limites_fecha(desde, hasta)
    return ReporteMovimientos(
        desde=desde,
        hasta=hasta,
        entradas=_totales(db, ["entrada"], inicio, fin),
        salidas=_totales(db, ["salida"], inicio, fin),
        traslados=_totales(db, ["traslado_salida"], inicio, fin),
        ajustes=_totales(db, ["ajuste", "anulacion_ajuste"], inicio, fin),
    )


def rotacion(
    db: Session, desde: date | None, hasta: date | None, limite: int
) -> ReporteRotacion:
    """Productos con mayor y menor cantidad despachada (movimientos 'salida')."""
    inicio, fin = limites_fecha(desde, hasta)
    despachos = (
        select(
            Movimiento.producto_id.label("producto_id"),
            func.sum(func.abs(Movimiento.cantidad)).label("despachado"),
        )
        .where(Movimiento.tipo == "salida")
    )
    if inicio is not None:
        despachos = despachos.where(Movimiento.fecha >= inicio)
    if fin is not None:
        despachos = despachos.where(Movimiento.fecha <= fin)
    despachos = despachos.group_by(Movimiento.producto_id).subquery()
    base = (
        select(Producto, func.coalesce(despachos.c.despachado, 0).label("despachado"))
        .outerjoin(despachos, Producto.id == despachos.c.producto_id)
        .where(Producto.activo.is_(True))
    )
    mayor = db.execute(base.order_by(func.coalesce(despachos.c.despachado, 0).desc(), Producto.id).limit(limite)).all()
    menor = db.execute(base.order_by(func.coalesce(despachos.c.despachado, 0).asc(), Producto.id).limit(limite)).all()

    def items(filas) -> list[ItemRotacion]:
        return [
            ItemRotacion(
                producto_id=p.id, sku=p.sku, nombre=p.nombre, cantidad_despachada=cantidad
            )
            for p, cantidad in filas
        ]

    return ReporteRotacion(
        desde=desde, hasta=hasta, mayor_rotacion=items(mayor), menor_rotacion=items(menor)
    )
