"""Pruebas de entradas: costo promedio, borradores, anulación y atomicidad."""
from app.models.producto import Producto
from tests.conftest import cabecera, linea, post_entrada


def _stock_total(client, token, producto_id):
    respuesta = client.get(f"/productos/{producto_id}", headers=cabecera(token))
    assert respuesta.status_code == 200
    return respuesta.json()["stockTotal"]


def test_costo_promedio_ponderado_dos_entradas(client, tokens, datos):
    # 10 unidades a 100 y luego 10 a 200 => costo promedio 150 (RN-04).
    r1 = post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 10, 100)])
    assert r1.status_code == 201
    r2 = post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 10, 200)])
    assert r2.status_code == 201
    detalle = client.get(f"/productos/{datos.producto.id}", headers=cabecera(tokens["consulta"]))
    assert detalle.json()["costoPromedio"] == 150
    assert detalle.json()["stockTotal"] == 20


def test_borrador_no_toca_stock_y_se_confirma(client, tokens, datos):
    respuesta = post_entrada(
        client, tokens["bodeguero"], datos, [linea(datos.producto.id, 10, 100)], confirmar=False
    )
    assert respuesta.status_code == 201
    assert respuesta.json()["estado"] == "borrador"
    assert _stock_total(client, tokens["consulta"], datos.producto.id) == 0
    movimientos = client.get("/movimientos", headers=cabecera(tokens["consulta"]))
    assert movimientos.json() == []
    confirmar = client.put(
        f"/entradas/{respuesta.json()['id']}/confirmar", headers=cabecera(tokens["bodeguero"])
    )
    assert confirmar.status_code == 200
    assert confirmar.json()["estado"] == "confirmada"
    assert _stock_total(client, tokens["consulta"], datos.producto.id) == 10


def test_confirmar_dos_veces_falla(client, tokens, datos):
    respuesta = post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 5, 100)])
    entrada_id = respuesta.json()["id"]
    repetir = client.put(f"/entradas/{entrada_id}/confirmar", headers=cabecera(tokens["bodeguero"]))
    assert repetir.status_code == 409
    assert repetir.json()["codigo"] == "ESTADO_INVALIDO"


def test_anular_entrada_deja_stock_como_estaba(client, tokens, datos):
    respuesta = post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 10, 100)])
    entrada_id = respuesta.json()["id"]
    anular = client.put(
        f"/entradas/{entrada_id}/anular", json={"motivo": "Error de digitación"},
        headers=cabecera(tokens["administrador"]),
    )
    assert anular.status_code == 200
    assert anular.json()["estado"] == "anulada"
    assert anular.json()["motivoAnulacion"] == "Error de digitación"
    assert _stock_total(client, tokens["consulta"], datos.producto.id) == 0
    movimientos = client.get(
        f"/movimientos?tipo=anulacion_entrada", headers=cabecera(tokens["consulta"])
    )
    assert len(movimientos.json()) == 1
    assert movimientos.json()[0]["cantidad"] == -10


def test_anular_entrada_sin_stock_suficiente_409(client, tokens, datos):
    respuesta = post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 10, 100)])
    from tests.conftest import post_salida
    salida = post_salida(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 8)])
    assert salida.status_code == 201
    anular = client.put(
        f"/entradas/{respuesta.json()['id']}/anular", json={"motivo": "Devolución total"},
        headers=cabecera(tokens["administrador"]),
    )
    assert anular.status_code == 409
    assert anular.json()["codigo"] == "STOCK_INSUFICIENTE"
    # No se modificó nada: el stock sigue siendo 2.
    assert _stock_total(client, tokens["consulta"], datos.producto.id) == 2


def test_bodeguero_no_anula_entradas(client, tokens, datos):
    respuesta = post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 5, 100)])
    anular = client.put(
        f"/entradas/{respuesta.json()['id']}/anular", json={"motivo": "Motivo válido"},
        headers=cabecera(tokens["bodeguero"]),
    )
    assert anular.status_code == 403


def test_motivo_de_anulacion_minimo_5_caracteres(client, tokens, datos):
    respuesta = post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 5, 100)])
    anular = client.put(
        f"/entradas/{respuesta.json()['id']}/anular", json={"motivo": "hola"},
        headers=cabecera(tokens["administrador"]),
    )
    assert anular.status_code == 400
    assert anular.json()["codigo"] == "VALIDACION"


def test_entrada_sin_lineas_rechazada(client, tokens, datos):
    respuesta = post_entrada(client, tokens["bodeguero"], datos, [])
    assert respuesta.status_code == 400


def test_cantidad_y_costo_invalidos_rechazados(client, tokens, datos):
    respuesta = post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 0, 100)])
    assert respuesta.status_code == 400
    respuesta = post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 5, -1)])
    assert respuesta.status_code == 400


def test_producto_inactivo_rechazado(client, tokens, datos, db):
    producto = db.get(Producto, datos.producto.id)
    producto.activo = False
    db.commit()
    respuesta = post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 5, 100)])
    assert respuesta.status_code == 409
    assert respuesta.json()["codigo"] == "ESTADO_INVALIDO"


def test_atomicidad_si_falla_una_linea_no_cambia_nada(client, tokens, datos):
    respuesta = post_entrada(client, tokens["bodeguero"], datos, [
        linea(datos.producto.id, 5, 100),
        linea(9999, 3, 50),  # producto inexistente
    ])
    assert respuesta.status_code == 404
    assert _stock_total(client, tokens["consulta"], datos.producto.id) == 0
    entradas = client.get("/entradas", headers=cabecera(tokens["consulta"]))
    assert entradas.json() == []
    movimientos = client.get("/movimientos", headers=cabecera(tokens["consulta"]))
    assert movimientos.json() == []


def test_filtros_del_listado(client, tokens, datos):
    post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 5, 100)])
    post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto2.id, 2, 50)], confirmar=False)
    respuesta = client.get("/entradas?estado=borrador", headers=cabecera(tokens["consulta"]))
    assert len(respuesta.json()) == 1
    respuesta = client.get(
        f"/entradas?proveedorId={datos.proveedor.id}&bodegaId={datos.bodega.id}",
        headers=cabecera(tokens["consulta"]),
    )
    assert len(respuesta.json()) == 2
    respuesta = client.get(
        "/entradas?desde=2020-01-01&hasta=2020-12-31", headers=cabecera(tokens["consulta"])
    )
    assert respuesta.json() == []


def test_anulacion_queda_en_auditoria(client, tokens, datos):
    respuesta = post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 5, 100)])
    client.put(
        f"/entradas/{respuesta.json()['id']}/anular", json={"motivo": "Factura equivocada"},
        headers=cabecera(tokens["administrador"]),
    )
    auditoria = client.get(
        "/auditoria?accion=entrada_anulada", headers=cabecera(tokens["administrador"])
    )
    assert len(auditoria.json()) == 1
