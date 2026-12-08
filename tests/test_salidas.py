"""Pruebas de salidas: stock, líneas repetidas, anulación y atomicidad."""
from app.tiempo import ahora
from tests.conftest import cabecera, linea, post_entrada, post_salida


def _stock(client, token, producto_id, bodega_id=None):
    respuesta = client.get(f"/productos/{producto_id}", headers=cabecera(token))
    cuerpo = respuesta.json()
    if bodega_id is None:
        return cuerpo["stockTotal"]
    for existencia in cuerpo["existencias"]:
        if existencia["bodegaId"] == bodega_id:
            return existencia["cantidad"]
    return 0


def test_salida_descuenta_stock_al_costo_promedio(client, tokens, datos):
    post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 10, 100)])
    respuesta = post_salida(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 3)])
    assert respuesta.status_code == 201
    cuerpo = respuesta.json()
    assert cuerpo["estado"] == "confirmada"
    assert cuerpo["total"] == 300
    assert cuerpo["lineas"][0]["costoUnitario"] == 100
    assert _stock(client, tokens["consulta"], datos.producto.id) == 7


def test_stock_insuficiente_rechaza_con_409(client, tokens, datos):
    post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 5, 100)])
    respuesta = post_salida(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 8)])
    assert respuesta.status_code == 409
    assert respuesta.json()["codigo"] == "STOCK_INSUFICIENTE"
    assert "Martillo" in respuesta.json()["mensaje"]
    assert _stock(client, tokens["consulta"], datos.producto.id) == 5


def test_stock_nunca_negativo_sin_existencia(client, tokens, datos):
    respuesta = post_salida(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 1)])
    assert respuesta.status_code == 409
    assert _stock(client, tokens["consulta"], datos.producto.id) == 0


def test_lineas_repetidas_se_suman_antes_de_validar(client, tokens, datos):
    post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 10, 100)])
    # 6 + 6 = 12 > 10 disponible: se rechaza TODO el documento.
    respuesta = post_salida(client, tokens["bodeguero"], datos, [
        linea(datos.producto.id, 6),
        linea(datos.producto.id, 6),
    ])
    assert respuesta.status_code == 409
    assert respuesta.json()["codigo"] == "STOCK_INSUFICIENTE"
    assert _stock(client, tokens["consulta"], datos.producto.id) == 10
    salidas = client.get("/salidas", headers=cabecera(tokens["consulta"]))
    assert salidas.json() == []


def test_lineas_repetidas_validas_se_agrupan(client, tokens, datos):
    post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 10, 100)])
    respuesta = post_salida(client, tokens["bodeguero"], datos, [
        linea(datos.producto.id, 4),
        linea(datos.producto.id, 4),
    ])
    assert respuesta.status_code == 201
    assert len(respuesta.json()["lineas"]) == 1
    assert respuesta.json()["lineas"][0]["cantidad"] == 8
    assert _stock(client, tokens["consulta"], datos.producto.id) == 2


def test_anular_salida_deja_stock_como_estaba(client, tokens, datos):
    post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 10, 100)])
    salida = post_salida(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 3)])
    anular = client.put(
        f"/salidas/{salida.json()['id']}/anular", json={"motivo": "Despacho equivocado"},
        headers=cabecera(tokens["administrador"]),
    )
    assert anular.status_code == 200
    assert anular.json()["estado"] == "anulada"
    assert _stock(client, tokens["consulta"], datos.producto.id) == 10
    movimientos = client.get(
        "/movimientos?tipo=anulacion_salida", headers=cabecera(tokens["consulta"])
    )
    assert movimientos.json()[0]["cantidad"] == 3


def test_bodeguero_no_anula_salidas(client, tokens, datos):
    post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 10, 100)])
    salida = post_salida(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 3)])
    anular = client.put(
        f"/salidas/{salida.json()['id']}/anular", json={"motivo": "Motivo válido"},
        headers=cabecera(tokens["bodeguero"]),
    )
    assert anular.status_code == 403


def test_anular_dos_veces_falla(client, tokens, datos):
    post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 10, 100)])
    salida = post_salida(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 3)])
    client.put(
        f"/salidas/{salida.json()['id']}/anular", json={"motivo": "Motivo válido"},
        headers=cabecera(tokens["administrador"]),
    )
    repetir = client.put(
        f"/salidas/{salida.json()['id']}/anular", json={"motivo": "Motivo válido"},
        headers=cabecera(tokens["administrador"]),
    )
    assert repetir.status_code == 409


def test_atomicidad_falla_segunda_linea_no_cambia_nada(client, tokens, datos):
    post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 10, 100)])
    # producto2 no tiene stock: la salida completa debe rechazarse.
    respuesta = post_salida(client, tokens["bodeguero"], datos, [
        linea(datos.producto.id, 5),
        linea(datos.producto2.id, 1),
    ])
    assert respuesta.status_code == 409
    assert _stock(client, tokens["consulta"], datos.producto.id) == 10
    assert _stock(client, tokens["consulta"], datos.producto2.id) == 0
    salidas = client.get("/salidas", headers=cabecera(tokens["consulta"]))
    assert salidas.json() == []
    movimientos = client.get(
        "/movimientos?tipo=salida", headers=cabecera(tokens["consulta"])
    )
    assert movimientos.json() == []


def test_motivo_invalido_rechazado(client, tokens, datos):
    respuesta = post_salida(
        client, tokens["bodeguero"], datos, [linea(datos.producto.id, 1)], motivo="regalo"
    )
    assert respuesta.status_code == 400


def test_salida_sin_lineas_rechazada(client, tokens, datos):
    respuesta = post_salida(client, tokens["bodeguero"], datos, [])
    assert respuesta.status_code == 400


def test_anulacion_queda_en_auditoria(client, tokens, datos):
    post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 10, 100)])
    salida = post_salida(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 3)])
    client.put(
        f"/salidas/{salida.json()['id']}/anular", json={"motivo": "Cliente devolvió"},
        headers=cabecera(tokens["administrador"]),
    )
    auditoria = client.get(
        "/auditoria?accion=salida_anulada", headers=cabecera(tokens["administrador"])
    )
    assert len(auditoria.json()) == 1


def test_filtros_del_listado_salidas(client, tokens, datos):
    post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 10, 100)])
    post_salida(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 3)], motivo="venta")
    salida2 = post_salida(
        client, tokens["bodeguero"], datos, [linea(datos.producto.id, 2)], motivo="consumo"
    )
    client.put(
        f"/salidas/{salida2.json()['id']}/anular", json={"motivo": "Consumo equivocado"},
        headers=cabecera(tokens["administrador"]),
    )
    h = cabecera(tokens["consulta"])
    assert len(client.get("/salidas", headers=h).json()) == 2
    assert len(client.get("/salidas?motivo=venta", headers=h).json()) == 1
    assert len(client.get("/salidas?estado=anulada", headers=h).json()) == 1
    assert len(client.get(f"/salidas?bodegaId={datos.bodega.id}", headers=h).json()) == 2
    assert client.get(f"/salidas?bodegaId={datos.bodega2.id}", headers=h).json() == []
    assert client.get("/salidas?desde=2020-01-01&hasta=2020-12-31", headers=h).json() == []
    hoy = ahora().date().isoformat()
    assert len(client.get(f"/salidas?desde={hoy}&hasta={hoy}", headers=h).json()) == 2
