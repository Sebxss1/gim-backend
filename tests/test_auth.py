"""Pruebas de login, JWT y bloqueo de cuenta."""
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app import config, main
from app.models.usuario import Usuario
from tests.conftest import cabecera


def test_login_ok_devuelve_token_camelcase(client, admin):
    respuesta = client.post("/auth/login", json={"correo": "admin@gim.com", "clave": "Admin1234"})
    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo["tokenType"] == "Bearer"
    assert cuerpo["accessToken"]
    assert cuerpo["usuario"]["rol"] == "administrador"
    assert "claveHash" not in cuerpo["usuario"]


def test_token_valido_autoriza_ruta_protegida(client, tokens):
    # Ajuste pedido: un token válido debe autorizar una ruta protegida.
    respuesta = client.get("/productos", headers=cabecera(tokens["administrador"]))
    assert respuesta.status_code == 200
    assert isinstance(respuesta.json(), list)


def test_jwt_sub_es_texto(client, tokens):
    payload = jwt.decode(
        tokens["administrador"], config.JWT_SECRET, algorithms=["HS256"]
    )
    assert isinstance(payload["sub"], str)
    assert int(payload["sub"]) > 0


def test_login_correo_inexistente(client, admin):
    respuesta = client.post("/auth/login", json={"correo": "nadie@gim.com", "clave": "Admin1234"})
    assert respuesta.status_code == 401
    assert respuesta.json()["codigo"] == "CREDENCIALES_INVALIDAS"


def test_login_clave_incorrecta(client, admin):
    respuesta = client.post("/auth/login", json={"correo": "admin@gim.com", "clave": "Incorrecta1"})
    assert respuesta.status_code == 401
    assert respuesta.json()["codigo"] == "CREDENCIALES_INVALIDAS"


def test_login_no_revela_si_fallo_correo_o_clave(client, admin):
    r1 = client.post("/auth/login", json={"correo": "nadie@gim.com", "clave": "Admin1234"})
    r2 = client.post("/auth/login", json={"correo": "admin@gim.com", "clave": "Incorrecta1"})
    assert r1.json()["mensaje"] == r2.json()["mensaje"]


def test_ruta_protegida_sin_token(client, admin):
    respuesta = client.get("/productos")
    assert respuesta.status_code == 401
    assert respuesta.json()["codigo"] == "SESION_INVALIDA"


def test_token_invalido(client, admin):
    respuesta = client.get("/productos", headers=cabecera("token-falso"))
    assert respuesta.status_code == 401
    assert respuesta.json()["codigo"] == "SESION_INVALIDA"


def test_token_expirado(client, admin):
    payload = {
        "sub": str(admin.id),
        "rol": admin.rol,
        "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
    }
    token = jwt.encode(payload, config.JWT_SECRET, algorithm="HS256")
    respuesta = client.get("/productos", headers=cabecera(token))
    assert respuesta.status_code == 401


def test_usuario_inactivo_no_inicia_sesion(client, consulta, db):
    usuario = db.get(Usuario, consulta.id)
    usuario.activo = False
    db.commit()
    respuesta = client.post("/auth/login", json={"correo": "consulta@gim.com", "clave": "Consulta1234"})
    assert respuesta.status_code == 401
    assert respuesta.json()["codigo"] == "CREDENCIALES_INVALIDAS"


def test_bloqueo_tras_5_intentos_fallidos(client, bodeguero):
    for intento in range(4):
        respuesta = client.post("/auth/login", json={"correo": "bodeguero@gim.com", "clave": "mal"})
        assert respuesta.status_code == 401
    quinto = client.post("/auth/login", json={"correo": "bodeguero@gim.com", "clave": "mal"})
    assert quinto.status_code == 423
    assert quinto.json()["codigo"] == "USUARIO_BLOQUEADO"
    # Incluso con la clave correcta, sigue bloqueado.
    correcto = client.post("/auth/login", json={"correo": "bodeguero@gim.com", "clave": "Bodega1234"})
    assert correcto.status_code == 423


def test_contador_se_reinicia_con_login_correcto(client, bodeguero):
    for _ in range(3):
        client.post("/auth/login", json={"correo": "bodeguero@gim.com", "clave": "mal"})
    ok = client.post("/auth/login", json={"correo": "bodeguero@gim.com", "clave": "Bodega1234"})
    assert ok.status_code == 200
    # Tras el reinicio, otros 4 fallos no bloquean (el contador volvió a 0).
    for _ in range(4):
        respuesta = client.post("/auth/login", json={"correo": "bodeguero@gim.com", "clave": "mal"})
        assert respuesta.status_code == 401


def test_admin_restaura_clave_y_desbloquea(client, tokens, bodeguero):
    for _ in range(5):
        client.post("/auth/login", json={"correo": "bodeguero@gim.com", "clave": "mal"})
    respuesta = client.put(
        f"/usuarios/{bodeguero.id}/clave",
        json={"claveNueva": "NuevaClave123"},
        headers=cabecera(tokens["administrador"]),
    )
    assert respuesta.status_code == 200
    login = client.post("/auth/login", json={"correo": "bodeguero@gim.com", "clave": "NuevaClave123"})
    assert login.status_code == 200


def test_login_bloqueado_queda_en_auditoria(client, tokens, bodeguero):
    for _ in range(5):
        client.post("/auth/login", json={"correo": "bodeguero@gim.com", "clave": "mal"})
    client.post("/auth/login", json={"correo": "bodeguero@gim.com", "clave": "Bodega1234"})
    respuesta = client.get("/auditoria?accion=login_bloqueado", headers=cabecera(tokens["administrador"]))
    assert respuesta.status_code == 200
    assert len(respuesta.json()) >= 2


def test_arranque_rechaza_secreto_faltante(monkeypatch):
    monkeypatch.setattr(config, "JWT_SECRET", "")
    with pytest.raises(RuntimeError) as exc:
        main._validar_secreto()
    assert "JWT_SECRET" in str(exc.value)
    assert "secrets.token_hex" in str(exc.value)


def test_arranque_rechaza_secreto_de_ejemplo(monkeypatch):
    secreto_ejemplo = main._secreto_ejemplo()
    assert secreto_ejemplo  # .env.example publica un valor de ejemplo
    monkeypatch.setattr(config, "JWT_SECRET", secreto_ejemplo)
    with pytest.raises(RuntimeError) as exc:
        main._validar_secreto()
    assert "ejemplo" in str(exc.value)


def test_arranque_acepta_secreto_propio(monkeypatch):
    monkeypatch.setattr(config, "JWT_SECRET", "un-secreto-propio-distinto-al-de-ejemplo")
    main._validar_secreto()  # no lanza
