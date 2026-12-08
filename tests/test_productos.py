"""Pruebas de productos: SKU único, filtros, detalle y SKU inmutable."""
from tests.conftest import cabecera, linea, post_entrada


def _producto_nuevo(datos, sku="SKU-900"):
    return {
        "sku": sku,
        "nombre": "Producto nuevo",
        "categoriaId": datos.categoria.id,
        "unidadId": datos.unidad.id,
        "precioVenta": 10.5,
        "stockMinimo": 2,
    }


def test_bodeguero_crea_producto(client, tokens, datos):
    respuesta = client.post(
        "/productos", json=_producto_nuevo(datos), headers=cabecera(tokens["bodeguero"])
    )
    assert respuesta.status_code == 201
    assert respuesta.json()["costoPromedio"] == 0
    assert isinstance(respuesta.json()["precioVenta"], (int, float))


def test_consulta_no_crea_productos(client, tokens, datos):
    respuesta = client.post(
        "/productos", json=_producto_nuevo(datos), headers=cabecera(tokens["consulta"])
    )
    assert respuesta.status_code == 403


def test_sku_duplicado_rechazado(client, tokens, datos):
    respuesta = client.post(
        "/productos", json=_producto_nuevo(datos, sku="SKU-001"),
        headers=cabecera(tokens["administrador"]),
    )
    assert respuesta.status_code == 409
    assert respuesta.json()["codigo"] == "DUPLICADO"


def test_filtros_de_listado(client, tokens, datos):
    respuesta = client.get("/productos?buscar=martillo", headers=cabecera(tokens["consulta"]))
    assert len(respuesta.json()) == 1
    respuesta = client.get("/productos?buscar=SKU-002", headers=cabecera(tokens["consulta"]))
    assert len(respuesta.json()) == 1
    respuesta = client.get(
        f"/productos?categoriaId={datos.categoria2.id}", headers=cabecera(tokens["consulta"])
    )
    assert len(respuesta.json()) == 1
    respuesta = client.get("/productos?activo=true&limite=1", headers=cabecera(tokens["consulta"]))
    assert len(respuesta.json()) == 1
    respuesta = client.get("/productos?limite=501", headers=cabecera(tokens["consulta"]))
    assert respuesta.status_code == 400


def test_detalle_con_existencias_y_stock_total(client, tokens, datos):
    post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 10, 100)])
    respuesta = client.get(
        f"/productos/{datos.producto.id}", headers=cabecera(tokens["consulta"])
    )
    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo["stockTotal"] == 10
    assert len(cuerpo["existencias"]) == 1
    assert cuerpo["existencias"][0]["bodegaId"] == datos.bodega.id
    assert cuerpo["existencias"][0]["cantidad"] == 10


def test_no_cambiar_sku_de_producto_con_movimientos(client, tokens, datos):
    post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 10, 100)])
    respuesta = client.put(
        f"/productos/{datos.producto.id}", json={"sku": "SKU-CAMBIO"},
        headers=cabecera(tokens["administrador"]),
    )
    assert respuesta.status_code == 409
    assert respuesta.json()["codigo"] == "EN_USO"


def test_cambiar_sku_sin_movimientos_si_se_puede(client, tokens, datos):
    respuesta = client.put(
        f"/productos/{datos.producto2.id}", json={"sku": "SKU-NUEVO"},
        headers=cabecera(tokens["bodeguero"]),
    )
    assert respuesta.status_code == 200
    assert respuesta.json()["sku"] == "SKU-NUEVO"


def test_actualizar_producto(client, tokens, datos):
    respuesta = client.put(
        f"/productos/{datos.producto.id}",
        json={"precioVenta": 30, "stockMinimo": 8, "activo": False},
        headers=cabecera(tokens["bodeguero"]),
    )
    assert respuesta.status_code == 200
    assert respuesta.json()["precioVenta"] == 30
    assert respuesta.json()["activo"] is False


def test_producto_inexistente_404(client, tokens):
    respuesta = client.get("/productos/9999", headers=cabecera(tokens["consulta"]))
    assert respuesta.status_code == 404
    assert respuesta.json()["codigo"] == "NO_ENCONTRADO"
