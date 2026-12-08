"""Pruebas de proveedores, asociaciones y compras."""
from tests.conftest import cabecera, linea, post_entrada


def _proveedor_nuevo(nit="901111111-1"):
    return {"nombre": "Proveedor Nuevo", "nit": nit, "contacto": "Ana", "telefono": "3001112233"}


def test_bodeguero_crea_proveedor(client, tokens):
    respuesta = client.post(
        "/proveedores", json=_proveedor_nuevo(), headers=cabecera(tokens["bodeguero"])
    )
    assert respuesta.status_code == 201


def test_nit_duplicado_rechazado(client, tokens, datos):
    respuesta = client.post(
        "/proveedores", json=_proveedor_nuevo(nit="900123456-1"),
        headers=cabecera(tokens["administrador"]),
    )
    assert respuesta.status_code == 409
    assert respuesta.json()["codigo"] == "DUPLICADO"


def test_consulta_no_crea_proveedores(client, tokens):
    respuesta = client.post(
        "/proveedores", json=_proveedor_nuevo(), headers=cabecera(tokens["consulta"])
    )
    assert respuesta.status_code == 403


def test_buscar_por_nombre_o_nit(client, tokens, datos):
    respuesta = client.get("/proveedores?buscar=andina", headers=cabecera(tokens["consulta"]))
    assert len(respuesta.json()) == 1
    respuesta = client.get("/proveedores?buscar=900123456", headers=cabecera(tokens["consulta"]))
    assert len(respuesta.json()) == 1


def test_asociacion_crea_y_actualiza(client, tokens, datos):
    respuesta = client.post(
        f"/proveedores/{datos.proveedor.id}/productos",
        json={"productoId": datos.producto.id, "costoReferencia": 90},
        headers=cabecera(tokens["bodeguero"]),
    )
    assert respuesta.status_code == 201
    # Repetir la asociación actualiza el costo, no duplica.
    respuesta = client.post(
        f"/proveedores/{datos.proveedor.id}/productos",
        json={"productoId": datos.producto.id, "costoReferencia": 95},
        headers=cabecera(tokens["bodeguero"]),
    )
    assert respuesta.status_code == 201
    detalle = client.get(
        f"/proveedores/{datos.proveedor.id}", headers=cabecera(tokens["consulta"])
    )
    assert detalle.status_code == 200
    productos = detalle.json()["productos"]
    assert len(productos) == 1
    assert productos[0]["costoReferencia"] == 95
    assert productos[0]["productoSku"] == "SKU-001"


def test_compras_del_proveedor(client, tokens, datos):
    post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 10, 100)])
    respuesta = client.get(
        f"/proveedores/{datos.proveedor.id}/compras", headers=cabecera(tokens["consulta"])
    )
    assert respuesta.status_code == 200
    compras = respuesta.json()
    assert len(compras) == 1
    assert compras[0]["total"] == 1000
    # Filtro de fechas que excluye todo (año pasado).
    respuesta = client.get(
        f"/proveedores/{datos.proveedor.id}/compras?desde=2020-01-01&hasta=2020-12-31",
        headers=cabecera(tokens["consulta"]),
    )
    assert respuesta.json() == []


def test_actualizar_proveedor(client, tokens, datos):
    respuesta = client.put(
        f"/proveedores/{datos.proveedor.id}",
        json={"telefono": "3209998877", "activo": False},
        headers=cabecera(tokens["bodeguero"]),
    )
    assert respuesta.status_code == 200
    assert respuesta.json()["activo"] is False
