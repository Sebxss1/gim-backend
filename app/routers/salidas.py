"""Rutas de salidas (despachos)."""
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.usuario import Usuario
from app.schemas.comun import MotivoRequest
from app.schemas.salidas import SalidaCrear, SalidaDetalle, SalidaResumen
from app.security import get_usuario_actual, require_roles
from app.services import salidas

router = APIRouter(prefix="/salidas", tags=["salidas"])


@router.get("", response_model=list[SalidaResumen])
def listar(
    desde: date | None = None,
    hasta: date | None = None,
    bodegaId: int | None = None,
    motivo: str | None = None,
    estado: str | None = None,
    limite: int = Query(100, ge=1, le=500),
    desplazamiento: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_usuario_actual),
):
    return salidas.listar(db, desde, hasta, bodegaId, motivo, estado, limite, desplazamiento)


@router.get("/{salida_id}", response_model=SalidaDetalle)
def obtener(
    salida_id: int,
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_usuario_actual),
):
    return salidas.obtener(db, salida_id)


@router.post("", response_model=SalidaDetalle, status_code=201)
def crear(
    datos: SalidaCrear,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(require_roles("administrador", "bodeguero")),
):
    return salidas.crear(db, datos, usuario)


@router.put("/{salida_id}/anular", response_model=SalidaDetalle)
def anular(
    salida_id: int,
    datos: MotivoRequest,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(require_roles("administrador")),
):
    return salidas.anular(db, salida_id, datos.motivo, usuario)
