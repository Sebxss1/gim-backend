"""Rutas de reportes: panel, alertas y reportes gerenciales."""
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.usuario import Usuario
from app.schemas.reportes import (
    AlertaSalida,
    PanelSalida,
    ReporteExistencias,
    ReporteMovimientos,
    ReporteRotacion,
)
from app.security import get_usuario_actual
from app.services import reportes

router = APIRouter(tags=["reportes"])


@router.get("/panel", response_model=PanelSalida)
def panel(db: Session = Depends(get_db), _: Usuario = Depends(get_usuario_actual)):
    return reportes.panel(db)


@router.get("/alertas", response_model=list[AlertaSalida])
def alertas(
    limite: int = Query(100, ge=1, le=500),
    desplazamiento: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_usuario_actual),
):
    return reportes.alertas(db, limite, desplazamiento)


@router.get("/reportes/existencias", response_model=ReporteExistencias)
def reporte_existencias(
    agruparPor: str = Query("bodega"),
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_usuario_actual),
):
    return reportes.existencias(db, agruparPor)


@router.get("/reportes/movimientos", response_model=ReporteMovimientos)
def reporte_movimientos(
    desde: date | None = None,
    hasta: date | None = None,
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_usuario_actual),
):
    return reportes.reporte_movimientos(db, desde, hasta)


@router.get("/reportes/rotacion", response_model=ReporteRotacion)
def reporte_rotacion(
    desde: date | None = None,
    hasta: date | None = None,
    limite: int = Query(10, ge=1, le=500),
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_usuario_actual),
):
    return reportes.rotacion(db, desde, hasta, limite)
