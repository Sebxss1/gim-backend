"""Pruebas de gestión de usuarios y claves."""
from tests.conftest import cabecera


def test_admin_crea_usuario(client, tokens):
    respuesta = client.post(
        "/usuarios",
        json={"nombre": "Nuevo", "correo": "nuevo@gim.com", "clave": "Clave1234", "rol": "bodeguero"},
        headers=cabecera(tokens["administrador"]),
    )
    assert respuesta.status_code == 201
    assert respuesta.json()["rol"] == "bodeguero"
    assert "claveHash" not in respuesta.json()


def test_correo_duplicado_rechazado(client, tokens, bodeguero):
    respuesta = client.post(
        "/usuarios",
        json={"nombre": "Otro", "correo": "bodeguero@gim.com", "clave": "Clave1234", "rol": "consulta"},
        headers=cabecera(tokens["administrador"]),
    )
    assert respuesta.status_code == 409
    assert respuesta.json()["codigo"] == "DUPLICADO"


def test_clave_corta_rechazada(client, tokens):
    respuesta = client.post(
        "/usuarios",
        json={"nombre": "Nuevo", "correo": "nuevo@gim.com", "clave": "corta", "rol": "consulta"},
        headers=cabecera(tokens["administrador"]),
    )
    assert respuesta.status_code == 400
    assert respuesta.json()["codigo"] == "VALIDACION"


def test_bodeguero_no_crea_usuarios(client, tokens):
    respuesta = client.post(
        "/usuarios",
        json={"nombre": "Nuevo", "correo": "nuevo@gim.com", "clave": "Clave1234", "rol": "consulta"},
        headers=cabecera(tokens["bodeguero"]),
    )
    assert respuesta.status_code == 403
    assert respuesta.json()["codigo"] == "SIN_PERMISO"


def test_listar_usuarios_solo_admin(client, tokens):
    assert client.get("/usuarios", headers=cabecera(tokens["administrador"])).status_code == 200
    assert client.get("/usuarios", headers=cabecera(tokens["bodeguero"])).status_code == 403
    assert client.get("/usuarios", headers=cabecera(tokens["consulta"])).status_code == 403


def test_admin_actualiza_rol_y_estado(client, tokens, consulta):
    respuesta = client.put(
        f"/usuarios/{consulta.id}",
        json={"rol": "bodeguero", "activo": False},
        headers=cabecera(tokens["administrador"]),
    )
    assert respuesta.status_code == 200
    assert respuesta.json()["rol"] == "bodeguero"
    assert respuesta.json()["activo"] is False


def test_ultimo_admin_no_se_desactiva_ni_pierde_rol(client, tokens, admin):
    respuesta = client.put(
        f"/usuarios/{admin.id}", json={"activo": False},
        headers=cabecera(tokens["administrador"]),
    )
    assert respuesta.status_code == 409
    assert respuesta.json()["codigo"] == "ESTADO_INVALIDO"
    respuesta = client.put(
        f"/usuarios/{admin.id}", json={"rol": "consulta"},
        headers=cabecera(tokens["administrador"]),
    )
    assert respuesta.status_code == 409


def test_cambio_de_clave_propia(client, tokens, bodeguero):
    respuesta = client.put(
        f"/usuarios/{bodeguero.id}/clave",
        json={"claveActual": "Bodega1234", "claveNueva": "OtraClave123"},
        headers=cabecera(tokens["bodeguero"]),
    )
    assert respuesta.status_code == 200
    login = client.post("/auth/login", json={"correo": "bodeguero@gim.com", "clave": "OtraClave123"})
    assert login.status_code == 200


def test_clave_propia_exige_clave_actual_correcta(client, tokens, bodeguero):
    respuesta = client.put(
        f"/usuarios/{bodeguero.id}/clave",
        json={"claveActual": "Incorrecta1", "claveNueva": "OtraClave123"},
        headers=cabecera(tokens["bodeguero"]),
    )
    assert respuesta.status_code == 401


def test_clave_nueva_debe_ser_distinta(client, tokens, bodeguero):
    respuesta = client.put(
        f"/usuarios/{bodeguero.id}/clave",
        json={"claveActual": "Bodega1234", "claveNueva": "Bodega1234"},
        headers=cabecera(tokens["bodeguero"]),
    )
    assert respuesta.status_code == 400
    assert respuesta.json()["codigo"] == "VALIDACION"


def test_bodeguero_no_cambia_clave_de_otro(client, tokens, consulta):
    respuesta = client.put(
        f"/usuarios/{consulta.id}/clave",
        json={"claveNueva": "OtraClave123"},
        headers=cabecera(tokens["bodeguero"]),
    )
    assert respuesta.status_code == 403


def test_admin_restaura_clave_sin_clave_actual(client, tokens, consulta):
    respuesta = client.put(
        f"/usuarios/{consulta.id}/clave",
        json={"claveNueva": "OtraClave123"},
        headers=cabecera(tokens["administrador"]),
    )
    assert respuesta.status_code == 200
    login = client.post("/auth/login", json={"correo": "consulta@gim.com", "clave": "OtraClave123"})
    assert login.status_code == 200


def test_cambios_de_usuario_quedan_en_auditoria(client, tokens, consulta):
    client.put(
        f"/usuarios/{consulta.id}", json={"activo": False},
        headers=cabecera(tokens["administrador"]),
    )
    respuesta = client.get(
        "/auditoria?accion=usuario_actualizado", headers=cabecera(tokens["administrador"])
    )
    assert respuesta.status_code == 200
    assert len(respuesta.json()) == 1
