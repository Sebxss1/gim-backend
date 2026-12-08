"""Seguridad: bcrypt para claves, PyJWT (HS256) para tokens y dependencias.

El campo sub del JWT se guarda como texto (str(id)) porque PyJWT 2.10+
rechaza un sub que no sea string; al leerlo se convierte a entero.
"""
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app import config
from app.database import get_db
from app.exceptions import SesionInvalidaError, SinPermisoError, ValidacionError
from app.models.usuario import Usuario

esquema_bearer = HTTPBearer(auto_error=False)


def hash_clave(clave: str) -> str:
    """Hash bcrypt. Rechaza claves de más de 72 bytes (límite de bcrypt)."""
    datos = clave.encode("utf-8")
    if len(datos) > 72:
        raise ValidacionError("La clave no puede superar 72 bytes.")
    return bcrypt.hashpw(datos, bcrypt.gensalt(rounds=config.BCRYPT_ROUNDS)).decode("utf-8")


def verificar_clave(clave: str, clave_hash: str) -> bool:
    datos = clave.encode("utf-8")
    if len(datos) > 72:
        return False
    try:
        return bcrypt.checkpw(datos, clave_hash.encode("utf-8"))
    except ValueError:
        return False


def crear_token(usuario: Usuario) -> str:
    ahora_utc = datetime.now(timezone.utc)
    payload = {
        "sub": str(usuario.id),
        "rol": usuario.rol,
        "iat": ahora_utc,
        "exp": ahora_utc + timedelta(minutes=config.JWT_MINUTOS_EXPIRACION),
    }
    return jwt.encode(payload, config.JWT_SECRET, algorithm="HS256")


def leer_token(token: str) -> dict:
    try:
        return jwt.decode(token, config.JWT_SECRET, algorithms=["HS256"])
    except jwt.PyJWTError as exc:
        raise SesionInvalidaError("Sesión inválida o expirada.") from exc


def get_usuario_actual(
    credenciales: HTTPAuthorizationCredentials | None = Depends(esquema_bearer),
    db: Session = Depends(get_db),
) -> Usuario:
    """Dependencia: valida el token Bearer y recarga el usuario activo."""
    if credenciales is None:
        raise SesionInvalidaError("Falta el token de sesión.")
    payload = leer_token(credenciales.credentials)
    try:
        usuario_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError) as exc:
        raise SesionInvalidaError("Token inválido.") from exc
    usuario = db.get(Usuario, usuario_id)
    if usuario is None or not usuario.activo:
        raise SesionInvalidaError("Sesión inválida o usuario inactivo.")
    return usuario


def require_roles(*roles: str):
    """Fábrica de dependencias: autoriza solo los roles indicados."""

    def dependencia(usuario: Usuario = Depends(get_usuario_actual)) -> Usuario:
        if usuario.rol not in roles:
            raise SinPermisoError("No tiene permiso para esta acción.")
        return usuario

    return dependencia
