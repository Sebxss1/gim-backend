"""Rutas de autenticación y usuarios."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.usuario import Usuario
from app.schemas.auth import LoginRequest, LoginResponse, UsuarioSesion
from app.schemas.comun import MensajeSalida
from app.schemas.usuarios import (
    ClaveCambio,
    UsuarioActualizar,
    UsuarioCrear,
    UsuarioSalida,
)
from app.security import get_usuario_actual, require_roles
from app.services import usuarios

router = APIRouter(tags=["auth y usuarios"])


@router.post("/auth/login", response_model=LoginResponse)
def login(datos: LoginRequest, db: Session = Depends(get_db)):
    usuario, token = usuarios.autenticar(db, datos.correo, datos.clave)
    return LoginResponse(
        access_token=token,
        token_type="Bearer",
        usuario=UsuarioSesion.model_validate(usuario),
    )


@router.get("/usuarios", response_model=list[UsuarioSalida])
def listar_usuarios(
    limite: int = Query(100, ge=1, le=500),
    desplazamiento: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    _: Usuario = Depends(require_roles("administrador")),
):
    return usuarios.listar(db, limite, desplazamiento)


@router.post("/usuarios", response_model=UsuarioSalida, status_code=201)
def crear_usuario(
    datos: UsuarioCrear,
    db: Session = Depends(get_db),
    actual: Usuario = Depends(require_roles("administrador")),
):
    return usuarios.crear(db, datos, actual)


@router.put("/usuarios/{usuario_id}", response_model=UsuarioSalida)
def actualizar_usuario(
    usuario_id: int,
    datos: UsuarioActualizar,
    db: Session = Depends(get_db),
    actual: Usuario = Depends(require_roles("administrador")),
):
    return usuarios.actualizar(db, usuario_id, datos, actual)


@router.put("/usuarios/{usuario_id}/clave", response_model=MensajeSalida)
def cambiar_clave(
    usuario_id: int,
    datos: ClaveCambio,
    db: Session = Depends(get_db),
    actual: Usuario = Depends(get_usuario_actual),
):
    usuarios.cambiar_clave(db, usuario_id, datos, actual)
    return MensajeSalida(mensaje="Clave actualizada correctamente.")
