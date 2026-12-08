"""Rutas de productos y kardex."""
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.usuario import Usuario
from app.schemas.movimientos import KardexSalida
from app.schemas.productos import (
    ProductoActualizar,
    ProductoCrear,
    ProductoDetalle,
    ProductoResumen,
    ProductoSalida,
)
from app.security import get_usuario_actual, require_roles
from app.services import movimientos, productos

router = APIRouter(prefix="/productos", tags=["productos"])


@router.get("", response_model=list[ProductoResumen])
def listar(
    buscar: str | None = None,
    categoriaId: int | None = None,
    activo: bool | None = None,
    bajoMinimo: bool = False,
    limite: int = Query(100, ge=1, le=500),
    desplazamiento: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_usuario_actual),
):
    return productos.listar(
        db, buscar, categoriaId, activo, limite, desplazamiento, bajo_minimo=bajoMinimo
    )


@router.get("/{producto_id}", response_model=ProductoDetalle)
def obtener(
    producto_id: int,
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_usuario_actual),
):
    return productos.obtener(db, producto_id)


@router.post("", response_model=ProductoSalida, status_code=201)
def crear(
    datos: ProductoCrear,
    db: Session = Depends(get_db),
    _: Usuario = Depends(require_roles("administrador", "bodeguero")),
):
    return productos.crear(db, datos)


@router.put("/{producto_id}", response_model=ProductoSalida)
def actualizar(
    producto_id: int,
    datos: ProductoActualizar,
    db: Session = Depends(get_db),
    _: Usuario = Depends(require_roles("administrador", "bodeguero")),
):
    return productos.actualizar(db, producto_id, datos)


@router.get("/{producto_id}/kardex", response_model=KardexSalida)
def kardex(
    producto_id: int,
    bodegaId: int | None = None,
    desde: date | None = None,
    hasta: date | None = None,
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_usuario_actual),
):
    return movimientos.kardex(db, producto_id, bodegaId, desde, hasta)
