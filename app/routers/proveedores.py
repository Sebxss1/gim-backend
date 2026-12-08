"""Rutas de proveedores."""
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.usuario import Usuario
from app.schemas.entradas import EntradaResumen
from app.schemas.proveedores import (
    AsociacionCrear,
    AsociacionSalida,
    ProveedorActualizar,
    ProveedorCrear,
    ProveedorDetalle,
    ProveedorSalida,
)
from app.security import get_usuario_actual, require_roles
from app.services import proveedores

router = APIRouter(prefix="/proveedores", tags=["proveedores"])


@router.get("", response_model=list[ProveedorSalida])
def listar(
    buscar: str | None = None,
    limite: int = Query(100, ge=1, le=500),
    desplazamiento: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_usuario_actual),
):
    return proveedores.listar(db, buscar, limite, desplazamiento)


@router.get("/{proveedor_id}", response_model=ProveedorDetalle)
def obtener(
    proveedor_id: int,
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_usuario_actual),
):
    proveedor = proveedores.obtener(db, proveedor_id)
    return ProveedorDetalle(
        **ProveedorSalida.model_validate(proveedor).model_dump(),
        productos=[AsociacionSalida.model_validate(a) for a in proveedor.asociaciones],
    )


@router.post("", response_model=ProveedorSalida, status_code=201)
def crear(
    datos: ProveedorCrear,
    db: Session = Depends(get_db),
    _: Usuario = Depends(require_roles("administrador", "bodeguero")),
):
    return proveedores.crear(db, datos)


@router.put("/{proveedor_id}", response_model=ProveedorSalida)
def actualizar(
    proveedor_id: int,
    datos: ProveedorActualizar,
    db: Session = Depends(get_db),
    _: Usuario = Depends(require_roles("administrador", "bodeguero")),
):
    return proveedores.actualizar(db, proveedor_id, datos)


@router.post("/{proveedor_id}/productos", response_model=AsociacionSalida, status_code=201)
def asociar_producto(
    proveedor_id: int,
    datos: AsociacionCrear,
    db: Session = Depends(get_db),
    _: Usuario = Depends(require_roles("administrador", "bodeguero")),
):
    return proveedores.asociar_producto(db, proveedor_id, datos)


@router.get("/{proveedor_id}/compras", response_model=list[EntradaResumen])
def compras(
    proveedor_id: int,
    desde: date | None = None,
    hasta: date | None = None,
    limite: int = Query(100, ge=1, le=500),
    desplazamiento: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_usuario_actual),
):
    return proveedores.compras(db, proveedor_id, desde, hasta, limite, desplazamiento)
