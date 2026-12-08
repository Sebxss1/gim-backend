"""Schemas de autenticación."""
from pydantic import Field

from app.schemas.comun import CamelModel


class LoginRequest(CamelModel):
    correo: str = Field(min_length=3, max_length=160)
    clave: str = Field(min_length=1, max_length=72)


class UsuarioSesion(CamelModel):
    id: int
    nombre: str
    correo: str
    rol: str


class LoginResponse(CamelModel):
    access_token: str
    token_type: str = "Bearer"
    usuario: UsuarioSesion
