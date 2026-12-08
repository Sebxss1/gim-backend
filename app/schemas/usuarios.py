"""Schemas de usuarios. Nunca se expone clave_hash."""
from datetime import datetime
from typing import Literal

from pydantic import Field

from app.schemas.comun import CamelModel

Rol = Literal["administrador", "bodeguero", "consulta"]


class UsuarioCrear(CamelModel):
    nombre: str = Field(min_length=2, max_length=120)
    correo: str = Field(min_length=3, max_length=160)
    clave: str = Field(min_length=8, max_length=72)
    rol: Rol


class UsuarioActualizar(CamelModel):
    nombre: str | None = Field(default=None, min_length=2, max_length=120)
    correo: str | None = Field(default=None, min_length=3, max_length=160)
    rol: Rol | None = None
    activo: bool | None = None


class UsuarioSalida(CamelModel):
    id: int
    nombre: str
    correo: str
    rol: str
    activo: bool
    creado_en: datetime


class ClaveCambio(CamelModel):
    clave_actual: str | None = None
    clave_nueva: str = Field(min_length=8, max_length=72)
