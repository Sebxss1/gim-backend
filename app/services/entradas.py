"""Entradas (compras): borrador, confirmación con costo promedio y anulación.

RN-04: al confirmar, costoNuevo = (stockTotal x costoActual + cantidad x
costoEntrada) / (stockTotal + cantidad). Al anular NO se recalcula el costo
promedio (decisión documentada en docs/modelo-datos.md).
"""
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.exceptions import (
    EstadoInvalidoError,
    NoEncontradoError,
    StockInsuficienteError,
)
from app.models.catalogo import Bodega
from app.models.entrada import Entrada, EntradaDetalle
from app.models.producto import Existencia, Producto
from app.models.proveedor import Proveedor
from app.models.usuario import Usuario
from app.schemas.entradas import EntradaCrear
from app.services import auditoria
from app.services.movimientos import obtener_existencia, registrar_movimiento, saldo_total
from app.tiempo import ahora, limites_fecha

CUATRO_DECIMALES = Decimal("0.0001")


def obtener(db: Session, entrada_id: int) -> Entrada:
    entrada = db.get(Entrada, entrada_id)
    if entrada is None:
        raise NoEncontradoError("Entrada no encontrada.")
    return entrada


def listar(
    db: Session,
    desde: date | None,
    hasta: date | None,
    proveedor_id: int | None,
    bodega_id: int | None,
    estado: str | None,
    limite: int,
    desplazamiento: int,
) -> list[Entrada]:
    inicio, fin = limites_fecha(desde, hasta)
    consulta = select(Entrada)
    if inicio is not None:
        consulta = consulta.where(Entrada.fecha >= inicio)
    if fin is not None:
        consulta = consulta.where(Entrada.fecha <= fin)
    if proveedor_id is not None:
        consulta = consulta.where(Entrada.proveedor_id == proveedor_id)
    if bodega_id is not None:
        consulta = consulta.where(Entrada.bodega_id == bodega_id)
    if estado is not None:
        consulta = consulta.where(Entrada.estado == estado)
    consulta = consulta.order_by(Entrada.fecha.desc(), Entrada.id.desc())
    return list(db.scalars(consulta.limit(limite).offset(desplazamiento)).all())


def _validar_encabezado(db: Session, proveedor_id: int, bodega_id: int) -> None:
    proveedor = db.get(Proveedor, proveedor_id)
    if proveedor is None:
        raise NoEncontradoError("Proveedor no encontrado.")
    if not proveedor.activo:
        raise EstadoInvalidoError("El proveedor está inactivo.")
    bodega = db.get(Bodega, bodega_id)
    if bodega is None:
        raise NoEncontradoError("Bodega no encontrada.")
    if not bodega.activo:
        raise EstadoInvalidoError("La bodega está inactiva.")


def _aplicar(db: Session, entrada: Entrada, usuario: Usuario) -> None:
    """Suma stock y recalcula el costo promedio ponderado (RN-04)."""
    for detalle in entrada.lineas:
        producto = db.get(Producto, detalle.producto_id)
        # Se bloquean todas las existencias del producto: el costo promedio
        # depende del stock total y no debe haber carreras (RN-09).
        existencias = list(
            db.scalars(
                select(Existencia)
                .where(Existencia.producto_id == producto.id)
                .with_for_update()
            ).all()
        )
        stock_total = sum((e.cantidad for e in existencias), Decimal(0))
        objetivo = next(
            (e for e in existencias if e.bodega_id == entrada.bodega_id), None
        )
        if objetivo is None:
            objetivo = Existencia(
                producto_id=producto.id, bodega_id=entrada.bodega_id, cantidad=Decimal(0)
            )
            db.add(objetivo)
            db.flush()
        cantidad = detalle.cantidad
        costo_nuevo = (
            stock_total * producto.costo_promedio + cantidad * detalle.costo_unitario
        ) / (stock_total + cantidad)
        producto.costo_promedio = costo_nuevo.quantize(CUATRO_DECIMALES, rounding=ROUND_HALF_UP)
        objetivo.cantidad += cantidad
        registrar_movimiento(
            db, producto.id, entrada.bodega_id, "entrada", cantidad,
            detalle.costo_unitario, objetivo.cantidad, stock_total + cantidad,
            usuario.id, "entrada", entrada.id,
        )
        db.flush()


def crear(db: Session, datos: EntradaCrear, usuario: Usuario) -> Entrada:
    _validar_encabezado(db, datos.proveedor_id, datos.bodega_id)
    entrada = Entrada(
        proveedor_id=datos.proveedor_id,
        bodega_id=datos.bodega_id,
        usuario_id=usuario.id,
        fecha=ahora(),
        documento=datos.documento,
        estado="borrador",
        total=Decimal(0),
    )
    db.add(entrada)
    db.flush()
    total = Decimal(0)
    for linea in datos.lineas:
        producto = db.get(Producto, linea.producto_id)
        if producto is None:
            raise NoEncontradoError("Producto no encontrado.")
        if not producto.activo:
            raise EstadoInvalidoError(f"El producto {producto.nombre} está inactivo.")
        db.add(
            EntradaDetalle(
                entrada_id=entrada.id,
                producto_id=linea.producto_id,
                cantidad=linea.cantidad,
                costo_unitario=linea.costo_unitario,
            )
        )
        total += linea.cantidad * linea.costo_unitario
    entrada.total = total
    if datos.confirmar:
        db.flush()
        _aplicar(db, entrada, usuario)
        entrada.estado = "confirmada"
    db.commit()
    db.refresh(entrada)
    return entrada


def confirmar(db: Session, entrada_id: int, usuario: Usuario) -> Entrada:
    entrada = obtener(db, entrada_id)
    if entrada.estado != "borrador":
        raise EstadoInvalidoError("Solo se puede confirmar una entrada en borrador.")
    _aplicar(db, entrada, usuario)
    entrada.estado = "confirmada"
    db.commit()
    db.refresh(entrada)
    return entrada


def anular(db: Session, entrada_id: int, motivo: str, usuario: Usuario) -> Entrada:
    """Anula una entrada confirmada y revierte el stock (solo administrador).

    Si la existencia actual de alguna línea no alcanza para revertirla, se
    rechaza todo con 409 y no se modifica nada.
    """
    entrada = obtener(db, entrada_id)
    if entrada.estado != "confirmada":
        raise EstadoInvalidoError("Solo se puede anular una entrada confirmada.")
    # Fase 1: validar todas las líneas antes de tocar nada (atomicidad).
    for detalle in entrada.lineas:
        existencia = obtener_existencia(db, detalle.producto_id, entrada.bodega_id)
        disponible = existencia.cantidad if existencia is not None else Decimal(0)
        if disponible < detalle.cantidad:
            producto = db.get(Producto, detalle.producto_id)
            raise StockInsuficienteError(
                f"No se puede anular: stock insuficiente de {producto.nombre} "
                f"en la bodega (disponible {disponible}, requerido {detalle.cantidad})."
            )
    # Fase 2: revertir. El costo promedio no se recalcula (RN-04).
    for detalle in entrada.lineas:
        existencia = obtener_existencia(db, detalle.producto_id, entrada.bodega_id)
        existencia.cantidad -= detalle.cantidad
        registrar_movimiento(
            db, detalle.producto_id, entrada.bodega_id, "anulacion_entrada",
            -detalle.cantidad, detalle.costo_unitario, existencia.cantidad,
            saldo_total(db, detalle.producto_id), usuario.id,
            "entrada", entrada.id, motivo,
        )
    entrada.estado = "anulada"
    entrada.motivo_anulacion = motivo
    entrada.anulada_por = usuario.id
    entrada.anulada_en = ahora()
    auditoria.registrar(
        db, usuario.id, "entrada_anulada", f"Entrada {entrada.id} anulada: {motivo}"
    )
    db.commit()
    db.refresh(entrada)
    return entrada
