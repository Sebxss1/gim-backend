"""Pruebas de autorización por rol en toda la API."""
from tests.conftest import cabecera, linea, post_entrada


def test_consulta_solo_lee(client, tokens, datos):
    permitidas = ["/productos", "/categorias", "/unidades", "/bodegas", "/proveedores",
                  "/entradas", "/salidas", "/movimientos", "/traslados", "/conteos",
                  "/panel", "/alertas"]
    for ruta in permitidas:
        assert client.get(ruta, headers=cabecera(tokens["consulta"])).status_code == 200, ruta
    prohibidas = [
        ("POST", "/productos", {"sku": "X", "nombre": "X", "categoriaId": datos.categoria.id, "unidadId": datos.unidad.id}),
        ("POST", "/categorias", {"nombre": "X"}),
        ("POST", "/unidades", {"nombre": "X", "abreviatura": "x"}),
        ("POST", "/bodegas", {"nombre": "X"}),
        ("POST", "/proveedores", {"nombre": "X", "nit": "123456"}),
        ("POST", "/entradas", {"proveedorId": datos.proveedor.id, "bodegaId": datos.bodega.id, "lineas": [linea(datos.producto.id, 1, 1)]}),
        ("POST", "/salidas", {"bodegaId": datos.bodega.id, "motivo": "venta", "lineas": [linea(datos.producto.id, 1)]}),
        ("POST", "/traslados", {"productoId": datos.producto.id, "bodegaOrigenId": datos.bodega.id, "bodegaDestinoId": datos.bodega2.id, "cantidad": 1}),
        ("POST", "/conteos", {"bodegaId": datos.bodega.id, "lineas": [{"productoId": datos.producto.id, "cantidadContada": 1}]}),
    ]
    for metodo, ruta, cuerpo in prohibidas:
        respuesta = client.request(metodo, ruta, json=cuerpo, headers=cabecera(tokens["consulta"]))
        assert respuesta.status_code == 403, ruta
        assert respuesta.json()["codigo"] == "SIN_PERMISO"


def test_bodeguero_crea_pero_no_anula_ni_administra(client, tokens, datos):
    entrada = post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 10, 100)])
    assert entrada.status_code == 201
    entrada_id = entrada.json()["id"]
    assert client.put(
        f"/entradas/{entrada_id}/anular", json={"motivo": "Motivo válido"},
        headers=cabecera(tokens["bodeguero"]),
    ).status_code == 403
    assert client.put(
        f"/entradas/{entrada_id}/confirmar", headers=cabecera(tokens["bodeguero"])
    ).status_code in (200, 409)  # puede confirmar (aquí ya confirmada: 409)
    assert client.post(
        "/categorias", json={"nombre": "Nueva"}, headers=cabecera(tokens["bodeguero"])
    ).status_code == 403
    assert client.get("/usuarios", headers=cabecera(tokens["bodeguero"])).status_code == 403
    assert client.get("/auditoria", headers=cabecera(tokens["bodeguero"])).status_code == 403


def test_administrador_puede_anular(client, tokens, datos):
    entrada = post_entrada(client, tokens["administrador"], datos, [linea(datos.producto.id, 10, 100)])
    respuesta = client.put(
        f"/entradas/{entrada.json()['id']}/anular", json={"motivo": "Motivo válido"},
        headers=cabecera(tokens["administrador"]),
    )
    assert respuesta.status_code == 200


def test_sin_sesion_todo_401(client, datos):
    rutas = ["/productos", "/entradas", "/salidas", "/movimientos", "/panel", "/usuarios", "/auditoria"]
    for ruta in rutas:
        assert client.get(ruta).status_code == 401, ruta


def test_error_tiene_formato_estable(client, tokens):
    respuesta = client.get("/productos/9999", headers=cabecera(tokens["consulta"]))
    cuerpo = respuesta.json()
    assert set(cuerpo.keys()) == {"codigo", "mensaje", "detalle"}
    assert cuerpo["codigo"] == "NO_ENCONTRADO"


def test_validacion_pydantic_en_espanol_y_400(client, tokens):
    respuesta = client.post("/categorias", json={}, headers=cabecera(tokens["administrador"]))
    assert respuesta.status_code == 400
    cuerpo = respuesta.json()
    assert cuerpo["codigo"] == "VALIDACION"
    assert cuerpo["mensaje"] == "Datos de entrada inválidos."
    assert isinstance(cuerpo["detalle"], list)
