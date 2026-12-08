"""Salidas (despachos): costo promedio vigente, validación atómica y anulación."""
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.exceptions import EstadoInvalidoError, NoEncontradoError, StockInsuficienteError
from app.models.catalogo import Bodega
from app.models.producto import Producto
from app.models.salida import Salida, SalidaDetalle
from app.models.usuario import Usuario
from app.schemas.salidas import SalidaCrear
from app.services import auditoria
from app.services.movimientos import (
    obtener_existencia,
    obtener_o_crear_existencia,
    registrar_movimiento,
    saldo_total,
)
from app.tiempo import ahora, limites_fecha


def obtener(db: Session, salida_id: int) -> Salida:
    salida = db.get(Salida, salida_id)
    if salida is None:
        raise NoEncontradoError("Salida no encontrada.")
    return salida


def listar(
    db: Session,
    desde: date | None,
    hasta: date | None,
    bodega_id: int | None,
    motivo: str | None,
    estado: str | None,
    limite: int,
    desplazamiento: int,
) -> list[Salida]:
    inicio, fin = limites_fecha(desde, hasta)
    consulta = select(Salida)
    if inicio is not None:
        consulta = consulta.where(Salida.fecha >= inicio)
    if fin is not None:
        consulta = consulta.where(Salida.fecha <= fin)
    if bodega_id is not None:
        consulta = consulta.where(Salida.bodega_id == bodega_id)
    if motivo is not None:
        consulta = consulta.where(Salida.motivo == motivo)
    if estado is not None:
        consulta = consulta.where(Salida.estado == estado)
    consulta = consulta.order_by(Salida.fecha.desc(), Salida.id.desc())
    return list(db.scalars(consulta.limit(limite).offset(desplazamiento)).all())


def crear(db: Session, datos: SalidaCrear, usuario: Usuario) -> Salida:
    bodega = db.get(Bodega, datos.bodega_id)
    if bodega is None:
        raise NoEncontradoError("Bodega no encontrada.")
    if not bodega.activo:
        raise EstadoInvalidoError("La bodega está inactiva.")
    # Se suman las líneas repetidas del mismo producto antes de validar.
    agrupadas: dict[int, Decimal] = {}
    for linea in datos.lineas:
        agrupadas[linea.producto_id] = (
            agrupadas.get(linea.producto_id, Decimal(0)) + linea.cantidad
        )
    # Fase 1: validar todo el documento; si algo falla no se modifica nada.
    existencias = {}
    for producto_id, cantidad in agrupadas.items():
        producto = db.get(Producto, producto_id)
        if producto is None:
            raise NoEncontradoError("Producto no encontrado.")
        if not producto.activo:
            raise EstadoInvalidoError(f"El producto {producto.nombre} está inactivo.")
        existencia = obtener_existencia(db, producto_id, datos.bodega_id)
        disponible = existencia.cantidad if existencia is not None else Decimal(0)
        if disponible < cantidad:
            raise StockInsuficienteError(
                f"Stock insuficiente de {producto.nombre} (SKU {producto.sku}): "
                f"disponible {disponible}, solicitado {cantidad}."
            )
        existencias[producto_id] = existencia
    # Fase 2: crear el documento completo (RN-09).
    salida = Salida(
        bodega_id=datos.bodega_id,
        usuario_id=usuario.id,
        fecha=ahora(),
        motivo=datos.motivo,
        documento=datos.documento,
        estado="confirmada",
        total=Decimal(0),
    )
    db.add(salida)
    db.flush()
    total = Decimal(0)
    for producto_id, cantidad in agrupadas.items():
        producto = db.get(Producto, producto_id)
        costo = producto.costo_promedio  # costo vigente al despachar
        db.add(
            SalidaDetalle(
                salida_id=salida.id,
                producto_id=producto_id,
                cantidad=cantidad,
                costo_unitario=costo,
            )
        )
        existencia = existencias[producto_id]
        if existencia is None:
            existencia = obtener_o_crear_existencia(db, producto_id, datos.bodega_id)
        existencia.cantidad -= cantidad
        total += cantidad * costo
        registrar_movimiento(
            db, producto_id, datos.bodega_id, "salida", -cantidad, costo,
            existencia.cantidad, saldo_total(db, producto_id), usuario.id,
            "salida", salida.id,
        )
    salida.total = total
    db.commit()
    db.refresh(salida)
    return salida


def anular(db: Session, salida_id: int, motivo: str, usuario: Usuario) -> Salida:
    """Anula una salida confirmada y devuelve el stock (solo administrador)."""
    salida = obtener(db, salida_id)
    if salida.estado != "confirmada":
        raise EstadoInvalidoError("Solo se puede anular una salida confirmada.")
    for detalle in salida.lineas:
        existencia = obtener_o_crear_existencia(db, detalle.producto_id, salida.bodega_id)
        existencia.cantidad += detalle.cantidad
        registrar_movimiento(
            db, detalle.producto_id, salida.bodega_id, "anulacion_salida",
            detalle.cantidad, detalle.costo_unitario, existencia.cantidad,
            saldo_total(db, detalle.producto_id), usuario.id,
            "salida", salida.id, motivo,
        )
    salida.estado = "anulada"
    salida.motivo_anulacion = motivo
    salida.anulada_por = usuario.id
    salida.anulada_en = ahora()
    auditoria.registrar(
        db, usuario.id, "salida_anulada", f"Salida {salida.id} anulada: {motivo}"
    )
    db.commit()
    db.refresh(salida)
    return salida
