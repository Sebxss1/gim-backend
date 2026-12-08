"""Rutas de entradas (compras)."""
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.usuario import Usuario
from app.schemas.comun import MotivoRequest
from app.schemas.entradas import EntradaCrear, EntradaDetalle, EntradaResumen
from app.security import get_usuario_actual, require_roles
from app.services import entradas

router = APIRouter(prefix="/entradas", tags=["entradas"])


@router.get("", response_model=list[EntradaResumen])
def listar(
    desde: date | None = None,
    hasta: date | None = None,
    proveedorId: int | None = None,
    bodegaId: int | None = None,
    estado: str | None = None,
    limite: int = Query(100, ge=1, le=500),
    desplazamiento: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_usuario_actual),
):
    return entradas.listar(db, desde, hasta, proveedorId, bodegaId, estado, limite, desplazamiento)


@router.get("/{entrada_id}", response_model=EntradaDetalle)
def obtener(
    entrada_id: int,
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_usuario_actual),
):
    return entradas.obtener(db, entrada_id)


@router.post("", response_model=EntradaDetalle, status_code=201)
def crear(
    datos: EntradaCrear,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(require_roles("administrador", "bodeguero")),
):
    return entradas.crear(db, datos, usuario)


@router.put("/{entrada_id}/confirmar", response_model=EntradaDetalle)
def confirmar(
    entrada_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(require_roles("administrador", "bodeguero")),
):
    return entradas.confirmar(db, entrada_id, usuario)


@router.put("/{entrada_id}/anular", response_model=EntradaDetalle)
def anular(
    entrada_id: int,
    datos: MotivoRequest,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(require_roles("administrador")),
):
    return entradas.anular(db, entrada_id, datos.motivo, usuario)
