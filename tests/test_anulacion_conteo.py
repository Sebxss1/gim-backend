from decimal import Decimal

import pytest
from sqlalchemy import select

from app.exceptions import EstadoInvalidoError, StockInsuficienteError
from app.models.movimiento import Auditoria, Movimiento
from app.models.producto import Existencia
from app.schemas.movimientos import ConteoCrear, LineaConteoCrear, TrasladoCrear
from app.schemas.salidas import LineaSalidaCrear, SalidaCrear
from app.services import movimientos, salidas


def test_anulacion_revierte_el_ajuste_real_y_conserva_traslados(db, datos, admin):
    producto_id = datos.producto.id
    origen, destino = datos.bodega.id, datos.bodega2.id
    db.add(Existencia(producto_id=producto_id, bodega_id=origen, cantidad=10))
    db.commit()
    conteo = movimientos.crear_conteo(
        db, ConteoCrear(bodega_id=origen, lineas=[
            LineaConteoCrear(producto_id=producto_id, cantidad_contada=8),
        ]), admin,
    )
    movimientos.crear_traslado(db, TrasladoCrear(
        producto_id=producto_id, bodega_origen_id=origen, bodega_destino_id=destino,
        cantidad=5,
    ), admin)
    movimientos.aprobar_conteo(db, conteo.id, "Conteo verificado", admin)
    assert conteo.lineas[0].diferencia == -2
    anulado = movimientos.anular_conteo(db, conteo.id, "Conteo equivocado", admin)
    assert anulado.estado == "anulado"
    assert db.get(Existencia, (producto_id, origen)).cantidad == 5
    assert db.get(Existencia, (producto_id, destino)).cantidad == 5
    reverso = db.scalar(select(Movimiento).where(Movimiento.tipo == "anulacion_ajuste"))
    assert reverso.cantidad == Decimal(-3)
    assert reverso.observacion == "Conteo equivocado"
    assert db.scalar(select(Auditoria).where(Auditoria.accion == "conteo_anulado"))
    with pytest.raises(EstadoInvalidoError):
        movimientos.anular_conteo(db, conteo.id, "Segundo intento", admin)


def test_anulacion_rechazada_no_revierte_ninguna_linea(db, datos, admin):
    primero, segundo = datos.producto.id, datos.producto2.id
    bodega_id = datos.bodega.id
    db.add(Existencia(producto_id=primero, bodega_id=bodega_id, cantidad=10))
    db.commit()
    conteo = movimientos.crear_conteo(db, ConteoCrear(bodega_id=bodega_id, lineas=[
        LineaConteoCrear(producto_id=primero, cantidad_contada=8),
        LineaConteoCrear(producto_id=segundo, cantidad_contada=5),
    ]), admin)
    movimientos.aprobar_conteo(db, conteo.id, "Conteo verificado", admin)
    salidas.crear(db, SalidaCrear(bodega_id=bodega_id, motivo="venta", lineas=[
        LineaSalidaCrear(producto_id=segundo, cantidad=2),
    ]), admin)
    with pytest.raises(StockInsuficienteError):
        movimientos.anular_conteo(db, conteo.id, "Stock ya despachado", admin)
    assert conteo.estado == "aprobado"
    assert db.get(Existencia, (primero, bodega_id)).cantidad == 8
    assert db.get(Existencia, (segundo, bodega_id)).cantidad == 3
    assert db.scalar(select(Movimiento).where(Movimiento.tipo == "anulacion_ajuste")) is None
