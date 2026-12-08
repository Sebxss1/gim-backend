"""Rutas de movimientos, traslados, conteos y auditoría."""
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.usuario import Usuario
from app.schemas.comun import MotivoRequest
from app.schemas.movimientos import (
    AuditoriaSalida,
    ConteoCrear,
    ConteoDetalle,
    ConteoResumen,
    MovimientoSalida,
    TrasladoCrear,
    TrasladoSalida,
)
from app.security import get_usuario_actual, require_roles
from app.services import auditoria, movimientos

router = APIRouter(tags=["movimientos, traslados, conteos y auditoría"])


@router.get("/movimientos", response_model=list[MovimientoSalida])
def listar_movimientos(
    tipo: str | None = None,
    usuarioId: int | None = None,
    productoId: int | None = None,
    bodegaId: int | None = None,
    desde: date | None = None,
    hasta: date | None = None,
    limite: int = Query(100, ge=1, le=500),
    desplazamiento: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_usuario_actual),
):
    return movimientos.listar_movimientos(
        db, tipo, usuarioId, productoId, bodegaId, desde, hasta, limite, desplazamiento
    )


@router.post("/traslados", response_model=TrasladoSalida, status_code=201)
def crear_traslado(
    datos: TrasladoCrear,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(require_roles("administrador", "bodeguero")),
):
    return movimientos.crear_traslado(db, datos, usuario)


@router.get("/traslados", response_model=list[TrasladoSalida])
def listar_traslados(
    limite: int = Query(100, ge=1, le=500),
    desplazamiento: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_usuario_actual),
):
    return movimientos.listar_traslados(db, limite, desplazamiento)


@router.get("/conteos", response_model=list[ConteoResumen])
def listar_conteos(
    limite: int = Query(100, ge=1, le=500),
    desplazamiento: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_usuario_actual),
):
    return movimientos.listar_conteos(db, limite, desplazamiento)


@router.get("/conteos/{conteo_id}", response_model=ConteoDetalle)
def obtener_conteo(
    conteo_id: int,
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_usuario_actual),
):
    return movimientos.obtener_conteo(db, conteo_id)


@router.post("/conteos", response_model=ConteoDetalle, status_code=201)
def crear_conteo(
    datos: ConteoCrear,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(require_roles("administrador", "bodeguero")),
):
    return movimientos.crear_conteo(db, datos, usuario)


@router.put("/conteos/{conteo_id}/aprobar", response_model=ConteoDetalle)
def aprobar_conteo(
    conteo_id: int,
    datos: MotivoRequest,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(require_roles("administrador")),
):
    return movimientos.aprobar_conteo(db, conteo_id, datos.motivo, usuario)


@router.put("/conteos/{conteo_id}/anular", response_model=ConteoDetalle)
def anular_conteo(
    conteo_id: int,
    datos: MotivoRequest,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(require_roles("administrador")),
):
    return movimientos.anular_conteo(db, conteo_id, datos.motivo, usuario)


@router.get("/auditoria", response_model=list[AuditoriaSalida])
def listar_auditoria(
    desde: date | None = None,
    hasta: date | None = None,
    usuarioId: int | None = None,
    accion: str | None = None,
    limite: int = Query(100, ge=1, le=500),
    desplazamiento: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    _: Usuario = Depends(require_roles("administrador")),
):
    return auditoria.listar(db, desde, hasta, usuarioId, accion, limite, desplazamiento)
