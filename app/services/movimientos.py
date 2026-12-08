"""Movimientos, kardex, traslados y conteos.

Aquí viven también los helpers de existencias que usan entradas y salidas
(bloqueo con with_for_update y registro de movimientos, RN-03 y RN-09).
"""
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.exceptions import (
    EstadoInvalidoError,
    NoEncontradoError,
    StockInsuficienteError,
    ValidacionError,
)
from app.models.catalogo import Bodega
from app.models.movimiento import Conteo, ConteoDetalle, Movimiento, Traslado
from app.models.producto import Existencia, Producto
from app.models.usuario import Usuario
from app.schemas.movimientos import (
    ConteoCrear,
    KardexSalida,
    MovimientoSalida,
    TrasladoCrear,
)
from app.services import auditoria
from app.tiempo import ahora, limites_fecha


# --- Helpers de existencias (compartidos con entradas y salidas) ------------

def obtener_existencia(
    db: Session, producto_id: int, bodega_id: int
) -> Existencia | None:
    """Bloquea la fila de existencia (with_for_update) si existe."""
    return db.scalar(
        select(Existencia)
        .where(
            Existencia.producto_id == producto_id,
            Existencia.bodega_id == bodega_id,
        )
        .with_for_update()
    )


def obtener_o_crear_existencia(db: Session, producto_id: int, bodega_id: int) -> Existencia:
    existencia = obtener_existencia(db, producto_id, bodega_id)
    if existencia is None:
        existencia = Existencia(
            producto_id=producto_id, bodega_id=bodega_id, cantidad=Decimal(0)
        )
        db.add(existencia)
        db.flush()
    return existencia


def saldo_total(db: Session, producto_id: int) -> Decimal:
    """Suma de existencias del producto en todas las bodegas."""
    db.flush()
    return db.scalar(
        select(func.coalesce(func.sum(Existencia.cantidad), 0)).where(
            Existencia.producto_id == producto_id
        )
    )


def registrar_movimiento(
    db: Session,
    producto_id: int,
    bodega_id: int,
    tipo: str,
    cantidad: Decimal,
    costo_unitario: Decimal | None,
    saldo_bodega: Decimal,
    saldo_total_producto: Decimal,
    usuario_id: int,
    documento_tipo: str,
    documento_id: int,
    observacion: str | None = None,
) -> Movimiento:
    movimiento = Movimiento(
        producto_id=producto_id,
        bodega_id=bodega_id,
        tipo=tipo,
        cantidad=cantidad,
        costo_unitario=costo_unitario,
        saldo_bodega=saldo_bodega,
        saldo_total=saldo_total_producto,
        fecha=ahora(),
        usuario_id=usuario_id,
        documento_tipo=documento_tipo,
        documento_id=documento_id,
        observacion=observacion,
    )
    db.add(movimiento)
    return movimiento


def _bodega_activa(db: Session, bodega_id: int) -> Bodega:
    bodega = db.get(Bodega, bodega_id)
    if bodega is None:
        raise NoEncontradoError("Bodega no encontrada.")
    if not bodega.activo:
        raise EstadoInvalidoError("La bodega está inactiva.")
    return bodega


def _producto_activo(db: Session, producto_id: int) -> Producto:
    producto = db.get(Producto, producto_id)
    if producto is None:
        raise NoEncontradoError("Producto no encontrado.")
    if not producto.activo:
        raise EstadoInvalidoError(f"El producto {producto.nombre} está inactivo.")
    return producto


# --- Movimientos ------------------------------------------------------------

def listar_movimientos(
    db: Session,
    tipo: str | None,
    usuario_id: int | None,
    producto_id: int | None,
    bodega_id: int | None,
    desde: date | None,
    hasta: date | None,
    limite: int,
    desplazamiento: int,
) -> list[Movimiento]:
    inicio, fin = limites_fecha(desde, hasta)
    consulta = select(Movimiento)
    if tipo is not None:
        consulta = consulta.where(Movimiento.tipo == tipo)
    if usuario_id is not None:
        consulta = consulta.where(Movimiento.usuario_id == usuario_id)
    if producto_id is not None:
        consulta = consulta.where(Movimiento.producto_id == producto_id)
    if bodega_id is not None:
        consulta = consulta.where(Movimiento.bodega_id == bodega_id)
    if inicio is not None:
        consulta = consulta.where(Movimiento.fecha >= inicio)
    if fin is not None:
        consulta = consulta.where(Movimiento.fecha <= fin)
    consulta = consulta.order_by(Movimiento.fecha.desc(), Movimiento.id.desc())
    return list(db.scalars(consulta.limit(limite).offset(desplazamiento)).all())


def kardex(
    db: Session,
    producto_id: int,
    bodega_id: int | None,
    desde: date | None,
    hasta: date | None,
) -> KardexSalida:
    """Kardex: saldoFinal siempre coincide con la existencia actual (RN-03).

    saldoInicial se calcula como saldoFinal menos la suma de los movimientos
    del rango, para que el cuadre sea exacto incluso con filtros de fecha.
    """
    producto = db.get(Producto, producto_id)
    if producto is None:
        raise NoEncontradoError("Producto no encontrado.")
    if bodega_id is not None:
        _bodega_activa(db, bodega_id)
        existencia = obtener_existencia(db, producto_id, bodega_id)
        saldo_final = existencia.cantidad if existencia is not None else Decimal(0)
    else:
        saldo_final = saldo_total(db, producto_id)
    inicio, fin = limites_fecha(desde, hasta)
    consulta = select(Movimiento).where(Movimiento.producto_id == producto_id)
    if bodega_id is not None:
        consulta = consulta.where(Movimiento.bodega_id == bodega_id)
    if inicio is not None:
        consulta = consulta.where(Movimiento.fecha >= inicio)
    if fin is not None:
        consulta = consulta.where(Movimiento.fecha <= fin)
    consulta = consulta.order_by(Movimiento.fecha, Movimiento.id)
    movimientos = list(db.scalars(consulta).all())
    suma_rango = sum((m.cantidad for m in movimientos), Decimal(0))
    return KardexSalida(
        producto_id=producto.id,
        sku=producto.sku,
        nombre=producto.nombre,
        bodega_id=bodega_id,
        saldo_inicial=saldo_final - suma_rango,
        movimientos=[MovimientoSalida.model_validate(m) for m in movimientos],
        saldo_final=saldo_final,
    )


# --- Traslados --------------------------------------------------------------

def listar_traslados(db: Session, limite: int, desplazamiento: int) -> list[Traslado]:
    consulta = select(Traslado).order_by(Traslado.fecha.desc(), Traslado.id.desc())
    return list(db.scalars(consulta.limit(limite).offset(desplazamiento)).all())


def crear_traslado(db: Session, datos: TrasladoCrear, usuario: Usuario) -> Traslado:
    if datos.bodega_origen_id == datos.bodega_destino_id:
        raise ValidacionError("La bodega origen y la destino deben ser distintas.")
    _bodega_activa(db, datos.bodega_origen_id)
    _bodega_activa(db, datos.bodega_destino_id)
    producto = _producto_activo(db, datos.producto_id)
    origen = obtener_o_crear_existencia(db, producto.id, datos.bodega_origen_id)
    if origen.cantidad < datos.cantidad:
        raise StockInsuficienteError(
            f"Stock insuficiente de {producto.nombre} en la bodega origen: "
            f"disponible {origen.cantidad}, solicitado {datos.cantidad}."
        )
    destino = obtener_o_crear_existencia(db, producto.id, datos.bodega_destino_id)
    origen.cantidad -= datos.cantidad
    destino.cantidad += datos.cantidad
    traslado = Traslado(
        producto_id=producto.id,
        bodega_origen_id=datos.bodega_origen_id,
        bodega_destino_id=datos.bodega_destino_id,
        cantidad=datos.cantidad,
        usuario_id=usuario.id,
        fecha=ahora(),
        observacion=datos.observacion,
    )
    db.add(traslado)
    db.flush()
    # El stock total del producto no cambia en un traslado.
    total = saldo_total(db, producto.id)
    registrar_movimiento(
        db, producto.id, datos.bodega_origen_id, "traslado_salida", -datos.cantidad,
        producto.costo_promedio, origen.cantidad, total, usuario.id,
        "traslado", traslado.id, datos.observacion,
    )
    registrar_movimiento(
        db, producto.id, datos.bodega_destino_id, "traslado_entrada", datos.cantidad,
        producto.costo_promedio, destino.cantidad, total, usuario.id,
        "traslado", traslado.id, datos.observacion,
    )
    auditoria.registrar(
        db, usuario.id, "traslado_creado",
        f"Traslado {traslado.id}: {producto.sku} x {datos.cantidad} "
        f"de bodega {datos.bodega_origen_id} a {datos.bodega_destino_id}.",
    )
    db.commit()
    db.refresh(traslado)
    return traslado


# --- Conteos ----------------------------------------------------------------

def listar_conteos(db: Session, limite: int, desplazamiento: int) -> list[Conteo]:
    consulta = select(Conteo).order_by(Conteo.fecha.desc(), Conteo.id.desc())
    return list(db.scalars(consulta.limit(limite).offset(desplazamiento)).all())


def obtener_conteo(db: Session, conteo_id: int, bloquear: bool = False) -> Conteo:
    conteo = db.get(Conteo, conteo_id, with_for_update=bloquear, populate_existing=bloquear)
    if conteo is None:
        raise NoEncontradoError("Conteo no encontrado.")
    return conteo


def crear_conteo(db: Session, datos: ConteoCrear, usuario: Usuario) -> Conteo:
    """Crea un conteo pendiente; no modifica existencias."""
    _bodega_activa(db, datos.bodega_id)
    conteo = Conteo(
        bodega_id=datos.bodega_id, usuario_id=usuario.id, fecha=ahora(), estado="pendiente"
    )
    db.add(conteo)
    db.flush()
    for linea in datos.lineas:
        if db.get(Producto, linea.producto_id) is None:
            raise NoEncontradoError("Producto no encontrado.")
        existencia = obtener_existencia(db, linea.producto_id, datos.bodega_id)
        sistema = existencia.cantidad if existencia is not None else Decimal(0)
        db.add(
            ConteoDetalle(
                conteo_id=conteo.id,
                producto_id=linea.producto_id,
                cantidad_sistema=sistema,
                cantidad_contada=linea.cantidad_contada,
                diferencia=linea.cantidad_contada - sistema,
            )
        )
    db.commit()
    db.refresh(conteo)
    return conteo


def aprobar_conteo(db: Session, conteo_id: int, motivo: str, usuario: Usuario) -> Conteo:
    """Ajusta las existencias a lo contado (contra la existencia actual)."""
    conteo = obtener_conteo(db, conteo_id, bloquear=True)
    if conteo.estado != "pendiente":
        raise EstadoInvalidoError("Solo se puede aprobar un conteo pendiente.")
    for detalle in conteo.lineas:
        producto = db.get(Producto, detalle.producto_id)
        existencia = obtener_o_crear_existencia(db, detalle.producto_id, conteo.bodega_id)
        # El ajuste usa la existencia actual, no la foto del conteo.
        ajuste = detalle.cantidad_contada - existencia.cantidad
        existencia.cantidad = detalle.cantidad_contada
        if ajuste != 0:
            registrar_movimiento(
                db, detalle.producto_id, conteo.bodega_id, "ajuste", ajuste,
                producto.costo_promedio, existencia.cantidad,
                saldo_total(db, detalle.producto_id), usuario.id,
                "conteo", conteo.id, motivo,
            )
    conteo.estado = "aprobado"
    conteo.aprobado_por = usuario.id
    conteo.aprobado_en = ahora()
    conteo.motivo_ajuste = motivo
    auditoria.registrar(
        db, usuario.id, "conteo_aprobado",
        f"Conteo {conteo.id} aprobado: {motivo}",
    )
    db.commit()
    db.refresh(conteo)
    return conteo


def anular_conteo(db: Session, conteo_id: int, motivo: str, usuario: Usuario) -> Conteo:
    """Revierte los movimientos que se aplicaron al aprobar el conteo."""
    conteo = obtener_conteo(db, conteo_id, bloquear=True)
    if conteo.estado != "aprobado":
        raise EstadoInvalidoError("Solo se puede anular un conteo aprobado.")
    ajustes = db.scalars(
        select(Movimiento).where(
            Movimiento.documento_tipo == "conteo",
            Movimiento.documento_id == conteo.id,
            Movimiento.tipo == "ajuste",
        ).order_by(Movimiento.producto_id, Movimiento.id)
    ).all()
    reversiones = {}
    for ajuste in ajustes:
        clave = (ajuste.producto_id, ajuste.bodega_id)
        anterior, _ = reversiones.get(clave, (Decimal(0), None))
        reversiones[clave] = (anterior - ajuste.cantidad, ajuste.costo_unitario)

    existencias = {}
    for (producto_id, bodega_id), (cantidad, _) in reversiones.items():
        existencia = obtener_existencia(db, producto_id, bodega_id)
        disponible = existencia.cantidad if existencia is not None else Decimal(0)
        saldo = disponible + cantidad
        if saldo < 0:
            producto = db.get(Producto, producto_id)
            raise StockInsuficienteError(
                f"No se puede anular el ajuste de {producto.nombre}: "
                f"disponible {disponible}, requerido {-cantidad}."
            )
        existencias[(producto_id, bodega_id)] = existencia

    for (producto_id, bodega_id), (cantidad, costo_unitario) in reversiones.items():
        if cantidad == 0:
            continue
        existencia = existencias[(producto_id, bodega_id)]
        if existencia is None:
            existencia = obtener_o_crear_existencia(db, producto_id, bodega_id)
        saldo = existencia.cantidad + cantidad
        existencia.cantidad = saldo
        registrar_movimiento(
            db, producto_id, bodega_id, "anulacion_ajuste",
            cantidad, costo_unitario, saldo,
            saldo_total(db, producto_id), usuario.id, "conteo", conteo.id, motivo,
        )
    conteo.estado = "anulado"
    auditoria.registrar(
        db, usuario.id, "conteo_anulado", f"Conteo {conteo.id} anulado: {motivo}"
    )
    db.commit()
    db.refresh(conteo)
    return conteo
