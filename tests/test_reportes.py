"""Pruebas de reportes: panel, alertas, existencias, movimientos y rotación."""
from tests.conftest import cabecera, linea, post_entrada, post_salida


def test_panel(client, tokens, datos):
    post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 10, 100)])
    respuesta = client.get("/panel", headers=cabecera(tokens["consulta"]))
    assert respuesta.status_code == 200
    panel = respuesta.json()
    assert panel["productosActivos"] == 2
    assert panel["valorInventario"] == 1000
    # producto2 tiene stock 0 y mínimo 0: 0 <= 0 dispara alerta (RN-07).
    assert panel["productosBajoMinimo"] == 1
    assert panel["movimientosHoy"] >= 1
    assert len(panel["ultimosMovimientos"]) <= 5


def test_alertas_stock_menor_o_igual_al_minimo(client, tokens, datos):
    post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 10, 100)])
    respuesta = client.get("/alertas", headers=cabecera(tokens["consulta"]))
    alertas = respuesta.json()
    assert [a["sku"] for a in alertas] == ["SKU-002"]
    # Al quedar el stock de producto1 en 4 (<= mínimo 5) también alerta.
    post_salida(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 6)])
    respuesta = client.get("/alertas", headers=cabecera(tokens["consulta"]))
    assert {a["sku"] for a in respuesta.json()} == {"SKU-001", "SKU-002"}


def test_reporte_existencias_por_bodega(client, tokens, datos):
    post_entrada(client, tokens["bodeguero"], datos, [
        linea(datos.producto.id, 10, 100),
        linea(datos.producto2.id, 4, 50),
    ])
    respuesta = client.get(
        "/reportes/existencias?agruparPor=bodega", headers=cabecera(tokens["consulta"])
    )
    assert respuesta.status_code == 200
    reporte = respuesta.json()
    assert reporte["totalGeneral"] == 1200
    assert len(reporte["grupos"]) == 1
    assert reporte["grupos"][0]["valor"] == 1200
    assert len(reporte["grupos"][0]["productos"]) == 2


def test_reporte_existencias_por_categoria(client, tokens, datos):
    post_entrada(client, tokens["bodeguero"], datos, [
        linea(datos.producto.id, 10, 100),
        linea(datos.producto2.id, 4, 50),
    ])
    respuesta = client.get(
        "/reportes/existencias?agruparPor=categoria", headers=cabecera(tokens["consulta"])
    )
    reporte = respuesta.json()
    assert len(reporte["grupos"]) == 2
    assert reporte["totalGeneral"] == 1200


def test_reporte_existencias_agrupacion_invalida(client, tokens):
    respuesta = client.get(
        "/reportes/existencias?agruparPor=proveedor", headers=cabecera(tokens["consulta"])
    )
    assert respuesta.status_code == 400


def test_reporte_movimientos_totales(client, tokens, datos):
    post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 10, 100)])
    post_salida(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 3)])
    client.post("/traslados", json={
        "productoId": datos.producto.id,
        "bodegaOrigenId": datos.bodega.id,
        "bodegaDestinoId": datos.bodega2.id,
        "cantidad": 2,
    }, headers=cabecera(tokens["bodeguero"]))
    respuesta = client.get("/reportes/movimientos", headers=cabecera(tokens["consulta"]))
    assert respuesta.status_code == 200
    reporte = respuesta.json()
    assert reporte["entradas"]["cantidadTotal"] == 10
    assert reporte["entradas"]["valorTotal"] == 1000
    assert reporte["salidas"]["cantidadTotal"] == 3
    assert reporte["salidas"]["valorTotal"] == 300
    assert reporte["traslados"]["cantidadTotal"] == 2
    assert reporte["ajustes"]["cantidadTotal"] == 0


def test_reporte_rotacion(client, tokens, datos):
    post_entrada(client, tokens["bodeguero"], datos, [
        linea(datos.producto.id, 10, 100),
        linea(datos.producto2.id, 10, 50),
    ])
    post_salida(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 6)])
    post_salida(client, tokens["bodeguero"], datos, [linea(datos.producto2.id, 2)])
    respuesta = client.get("/reportes/rotacion", headers=cabecera(tokens["consulta"]))
    assert respuesta.status_code == 200
    reporte = respuesta.json()
    assert reporte["mayorRotacion"][0]["sku"] == "SKU-001"
    assert reporte["mayorRotacion"][0]["cantidadDespachada"] == 6
    assert reporte["menorRotacion"][0]["sku"] == "SKU-002"
    assert reporte["menorRotacion"][0]["cantidadDespachada"] == 2


def test_reportes_requieren_sesion(client, datos):
    for ruta in ("/panel", "/alertas", "/reportes/existencias", "/reportes/movimientos", "/reportes/rotacion"):
        assert client.get(ruta).status_code == 401
