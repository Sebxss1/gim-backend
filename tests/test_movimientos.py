"""Pruebas de kardex, traslados, conteos, movimientos y auditoría."""
from tests.conftest import cabecera, linea, post_entrada, post_salida
from app.tiempo import ahora


def _stock(client, token, producto_id, bodega_id=None):
    cuerpo = client.get(f"/productos/{producto_id}", headers=cabecera(token)).json()
    if bodega_id is None:
        return cuerpo["stockTotal"]
    for existencia in cuerpo["existencias"]:
        if existencia["bodegaId"] == bodega_id:
            return existencia["cantidad"]
    return 0


def test_kardex_saldo_final_coincide_con_existencia(client, tokens, datos):
    post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 10, 100)])
    post_salida(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 3)])
    respuesta = client.get(
        f"/productos/{datos.producto.id}/kardex", headers=cabecera(tokens["consulta"])
    )
    assert respuesta.status_code == 200
    kardex = respuesta.json()
    assert kardex["productoId"] == datos.producto.id
    assert kardex["sku"] == "SKU-001"
    assert kardex["saldoInicial"] == 0
    assert kardex["saldoFinal"] == 7
    assert kardex["saldoFinal"] == _stock(client, tokens["consulta"], datos.producto.id)
    assert len(kardex["movimientos"]) == 2
    assert kardex["movimientos"][0]["cantidad"] == 10
    assert kardex["movimientos"][1]["cantidad"] == -3


def test_kardex_por_bodega(client, tokens, datos):
    post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 10, 100)])
    client.post("/traslados", json={
        "productoId": datos.producto.id,
        "bodegaOrigenId": datos.bodega.id,
        "bodegaDestinoId": datos.bodega2.id,
        "cantidad": 4,
    }, headers=cabecera(tokens["bodeguero"]))
    respuesta = client.get(
        f"/productos/{datos.producto.id}/kardex?bodegaId={datos.bodega.id}",
        headers=cabecera(tokens["consulta"]),
    )
    kardex = respuesta.json()
    assert kardex["saldoFinal"] == 6
    assert kardex["saldoFinal"] == _stock(client, tokens["consulta"], datos.producto.id, datos.bodega.id)
    respuesta_total = client.get(
        f"/productos/{datos.producto.id}/kardex", headers=cabecera(tokens["consulta"])
    )
    assert respuesta_total.json()["saldoFinal"] == 10


def test_kardex_con_filtro_de_fechas_cuadra(client, tokens, datos):
    post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 10, 100)])
    hoy = ahora().date().isoformat()
    respuesta = client.get(
        f"/productos/{datos.producto.id}/kardex?desde={hoy}&hasta={hoy}",
        headers=cabecera(tokens["consulta"]),
    )
    kardex = respuesta.json()
    assert kardex["saldoInicial"] == 0
    assert kardex["saldoFinal"] == 10
    # Un rango vacío no incluye movimientos y el saldo inicial = final.
    respuesta = client.get(
        f"/productos/{datos.producto.id}/kardex?desde=2020-01-01&hasta=2020-12-31",
        headers=cabecera(tokens["consulta"]),
    )
    kardex = respuesta.json()
    assert kardex["movimientos"] == []
    assert kardex["saldoInicial"] == kardex["saldoFinal"] == 10


def test_traslado_no_cambia_stock_total(client, tokens, datos):
    post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 10, 100)])
    respuesta = client.post("/traslados", json={
        "productoId": datos.producto.id,
        "bodegaOrigenId": datos.bodega.id,
        "bodegaDestinoId": datos.bodega2.id,
        "cantidad": 4,
        "observacion": "Reubicación",
    }, headers=cabecera(tokens["bodeguero"]))
    assert respuesta.status_code == 201
    assert _stock(client, tokens["consulta"], datos.producto.id) == 10
    assert _stock(client, tokens["consulta"], datos.producto.id, datos.bodega.id) == 6
    assert _stock(client, tokens["consulta"], datos.producto.id, datos.bodega2.id) == 4
    movimientos = client.get(
        f"/movimientos?productoId={datos.producto.id}", headers=cabecera(tokens["consulta"])
    ).json()
    tipos = {m["tipo"] for m in movimientos}
    assert {"traslado_salida", "traslado_entrada"} <= tipos
    traslado_id = respuesta.json()["id"]
    ids = {m["documentoId"] for m in movimientos if m["tipo"].startswith("traslado")}
    assert ids == {traslado_id}


def test_traslado_misma_bodega_rechazado(client, tokens, datos):
    respuesta = client.post("/traslados", json={
        "productoId": datos.producto.id,
        "bodegaOrigenId": datos.bodega.id,
        "bodegaDestinoId": datos.bodega.id,
        "cantidad": 1,
    }, headers=cabecera(tokens["bodeguero"]))
    assert respuesta.status_code == 400
    assert respuesta.json()["codigo"] == "VALIDACION"


def test_traslado_stock_insuficiente(client, tokens, datos):
    post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 2, 100)])
    respuesta = client.post("/traslados", json={
        "productoId": datos.producto.id,
        "bodegaOrigenId": datos.bodega.id,
        "bodegaDestinoId": datos.bodega2.id,
        "cantidad": 5,
    }, headers=cabecera(tokens["bodeguero"]))
    assert respuesta.status_code == 409
    assert _stock(client, tokens["consulta"], datos.producto.id, datos.bodega.id) == 2


def test_traslado_queda_en_auditoria(client, tokens, datos):
    post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 5, 100)])
    client.post("/traslados", json={
        "productoId": datos.producto.id,
        "bodegaOrigenId": datos.bodega.id,
        "bodegaDestinoId": datos.bodega2.id,
        "cantidad": 1,
    }, headers=cabecera(tokens["bodeguero"]))
    auditoria = client.get(
        "/auditoria?accion=traslado_creado", headers=cabecera(tokens["administrador"])
    )
    assert len(auditoria.json()) == 1


def test_conteo_pendiente_no_toca_stock(client, tokens, datos):
    post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 10, 100)])
    respuesta = client.post("/conteos", json={
        "bodegaId": datos.bodega.id,
        "lineas": [{"productoId": datos.producto.id, "cantidadContada": 7}],
    }, headers=cabecera(tokens["bodeguero"]))
    assert respuesta.status_code == 201
    conteo = respuesta.json()
    assert conteo["estado"] == "pendiente"
    assert conteo["lineas"][0]["cantidadSistema"] == 10
    assert conteo["lineas"][0]["diferencia"] == -3
    assert _stock(client, tokens["consulta"], datos.producto.id) == 10


def test_conteo_aprobado_deja_existencia_igual_al_conteo(client, tokens, datos):
    post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 10, 100)])
    conteo = client.post("/conteos", json={
        "bodegaId": datos.bodega.id,
        "lineas": [{"productoId": datos.producto.id, "cantidadContada": 7}],
    }, headers=cabecera(tokens["bodeguero"])).json()
    aprobar = client.put(
        f"/conteos/{conteo['id']}/aprobar", json={"motivo": "Ajuste por conteo físico"},
        headers=cabecera(tokens["administrador"]),
    )
    assert aprobar.status_code == 200
    assert aprobar.json()["estado"] == "aprobado"
    assert _stock(client, tokens["consulta"], datos.producto.id) == 7
    ajustes = client.get("/movimientos?tipo=ajuste", headers=cabecera(tokens["consulta"])).json()
    assert len(ajustes) == 1
    assert ajustes[0]["cantidad"] == -3


def test_conteo_aprobado_usa_existencia_actual_no_la_foto(client, tokens, datos):
    post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 10, 100)])
    conteo = client.post("/conteos", json={
        "bodegaId": datos.bodega.id,
        "lineas": [{"productoId": datos.producto.id, "cantidadContada": 8}],
    }, headers=cabecera(tokens["bodeguero"])).json()
    # Entre el conteo y la aprobación sale stock: el ajuste debe usar 5, no 10.
    post_salida(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 5)])
    aprobar = client.put(
        f"/conteos/{conteo['id']}/aprobar", json={"motivo": "Conteo físico final"},
        headers=cabecera(tokens["administrador"]),
    )
    assert aprobar.status_code == 200
    assert _stock(client, tokens["consulta"], datos.producto.id) == 8
    ajustes = client.get("/movimientos?tipo=ajuste", headers=cabecera(tokens["consulta"])).json()
    assert ajustes[0]["cantidad"] == 3  # 8 contadas - 5 actuales


def test_conteo_aprobado_dos_veces_falla(client, tokens, datos):
    post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 10, 100)])
    conteo = client.post("/conteos", json={
        "bodegaId": datos.bodega.id,
        "lineas": [{"productoId": datos.producto.id, "cantidadContada": 10}],
    }, headers=cabecera(tokens["bodeguero"])).json()
    client.put(
        f"/conteos/{conteo['id']}/aprobar", json={"motivo": "Sin diferencias"},
        headers=cabecera(tokens["administrador"]),
    )
    repetir = client.put(
        f"/conteos/{conteo['id']}/aprobar", json={"motivo": "Sin diferencias"},
        headers=cabecera(tokens["administrador"]),
    )
    assert repetir.status_code == 409


def test_bodeguero_no_aprueba_conteos(client, tokens, datos):
    conteo = client.post("/conteos", json={
        "bodegaId": datos.bodega.id,
        "lineas": [{"productoId": datos.producto.id, "cantidadContada": 1}],
    }, headers=cabecera(tokens["bodeguero"])).json()
    respuesta = client.put(
        f"/conteos/{conteo['id']}/aprobar", json={"motivo": "Motivo válido"},
        headers=cabecera(tokens["bodeguero"]),
    )
    assert respuesta.status_code == 403


def test_conteo_aprobado_queda_en_auditoria(client, tokens, datos):
    conteo = client.post("/conteos", json={
        "bodegaId": datos.bodega.id,
        "lineas": [{"productoId": datos.producto.id, "cantidadContada": 0}],
    }, headers=cabecera(tokens["bodeguero"])).json()
    client.put(
        f"/conteos/{conteo['id']}/aprobar", json={"motivo": "Bodega vacía verificada"},
        headers=cabecera(tokens["administrador"]),
    )
    auditoria = client.get(
        "/auditoria?accion=conteo_aprobado", headers=cabecera(tokens["administrador"])
    )
    assert len(auditoria.json()) == 1


def test_filtros_de_movimientos(client, tokens, datos, bodeguero):
    post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 10, 100)])
    post_salida(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 2)])
    respuesta = client.get("/movimientos?tipo=entrada", headers=cabecera(tokens["consulta"]))
    assert len(respuesta.json()) == 1
    respuesta = client.get(
        f"/movimientos?productoId={datos.producto.id}&bodegaId={datos.bodega.id}&usuarioId={bodeguero.id}",
        headers=cabecera(tokens["consulta"]),
    )
    assert len(respuesta.json()) == 2


def test_auditoria_solo_administrador(client, tokens):
    assert client.get("/auditoria", headers=cabecera(tokens["administrador"])).status_code == 200
    assert client.get("/auditoria", headers=cabecera(tokens["bodeguero"])).status_code == 403
    assert client.get("/auditoria", headers=cabecera(tokens["consulta"])).status_code == 403


def test_listados_son_arreglos_simples(client, tokens, datos):
    for ruta in ("/movimientos", "/traslados", "/conteos", "/entradas", "/salidas"):
        respuesta = client.get(ruta, headers=cabecera(tokens["consulta"]))
        assert respuesta.status_code == 200
        assert isinstance(respuesta.json(), list)
