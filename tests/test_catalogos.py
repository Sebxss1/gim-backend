"""Pruebas de catálogos y reglas de desactivación."""
from tests.conftest import cabecera, linea, post_entrada


def test_crear_categoria_duplicada_rechazada(client, tokens, datos):
    respuesta = client.post(
        "/categorias", json={"nombre": "Herramientas"},
        headers=cabecera(tokens["administrador"]),
    )
    assert respuesta.status_code == 409
    assert respuesta.json()["codigo"] == "DUPLICADO"


def test_bodeguero_no_crea_categorias(client, tokens):
    respuesta = client.post(
        "/categorias", json={"nombre": "Nueva"},
        headers=cabecera(tokens["bodeguero"]),
    )
    assert respuesta.status_code == 403


def test_consulta_si_lista_catalogos(client, tokens, datos):
    for ruta in ("/categorias", "/unidades", "/bodegas"):
        respuesta = client.get(ruta, headers=cabecera(tokens["consulta"]))
        assert respuesta.status_code == 200
        assert isinstance(respuesta.json(), list)


def test_actualizar_categoria(client, tokens, datos):
    respuesta = client.put(
        f"/categorias/{datos.categoria.id}",
        json={"nombre": "Herramientas manuales", "activo": False},
        headers=cabecera(tokens["administrador"]),
    )
    assert respuesta.status_code == 200
    assert respuesta.json()["nombre"] == "Herramientas manuales"
    assert respuesta.json()["activo"] is False


def test_unidad_duplicada_rechazada(client, tokens, datos):
    respuesta = client.post(
        "/unidades", json={"nombre": "Unidad", "abreviatura": "u"},
        headers=cabecera(tokens["administrador"]),
    )
    assert respuesta.status_code == 409


def test_no_desactivar_unidad_usada_por_productos_activos(client, tokens, datos):
    respuesta = client.put(
        f"/unidades/{datos.unidad.id}", json={"activo": False},
        headers=cabecera(tokens["administrador"]),
    )
    assert respuesta.status_code == 409
    assert respuesta.json()["codigo"] == "EN_USO"


def test_no_desactivar_bodega_con_existencias(client, tokens, datos):
    entrada = post_entrada(client, tokens["bodeguero"], datos, [linea(datos.producto.id, 10, 100)])
    assert entrada.status_code == 201
    respuesta = client.put(
        f"/bodegas/{datos.bodega.id}", json={"activo": False},
        headers=cabecera(tokens["administrador"]),
    )
    assert respuesta.status_code == 409
    assert respuesta.json()["codigo"] == "EN_USO"


def test_desactivar_bodega_vacia_si_se_puede(client, tokens, datos):
    respuesta = client.put(
        f"/bodegas/{datos.bodega2.id}", json={"activo": False},
        headers=cabecera(tokens["administrador"]),
    )
    assert respuesta.status_code == 200
    assert respuesta.json()["activo"] is False


def test_existencias_por_bodega_con_filtro_categoria(client, tokens, datos):
    post_entrada(client, tokens["bodeguero"], datos, [
        linea(datos.producto.id, 10, 100),
        linea(datos.producto2.id, 4, 50),
    ])
    respuesta = client.get(
        f"/bodegas/{datos.bodega.id}/existencias", headers=cabecera(tokens["consulta"])
    )
    assert respuesta.status_code == 200
    filas = respuesta.json()
    assert len(filas) == 2
    assert isinstance(filas[0]["cantidad"], (int, float))  # número JSON, no texto
    respuesta = client.get(
        f"/bodegas/{datos.bodega.id}/existencias?categoriaId={datos.categoria.id}",
        headers=cabecera(tokens["consulta"]),
    )
    assert len(respuesta.json()) == 1
    assert respuesta.json()[0]["sku"] == "SKU-001"


def test_bodega_inexistente_404(client, tokens):
    respuesta = client.get("/bodegas/9999/existencias", headers=cabecera(tokens["consulta"]))
    assert respuesta.status_code == 404
    assert respuesta.json()["codigo"] == "NO_ENCONTRADO"
