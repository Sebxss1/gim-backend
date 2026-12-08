"""Rutas de catálogos: categorías, unidades y bodegas."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.usuario import Usuario
from app.schemas.catalogos import (
    BodegaActualizar,
    BodegaCrear,
    BodegaSalida,
    CategoriaActualizar,
    CategoriaCrear,
    CategoriaSalida,
    ExistenciaBodegaSalida,
    UnidadActualizar,
    UnidadCrear,
    UnidadSalida,
)
from app.security import get_usuario_actual, require_roles
from app.services import catalogos

router = APIRouter(tags=["catálogos"])


# --- Categorías -------------------------------------------------------------

@router.get("/categorias", response_model=list[CategoriaSalida])
def listar_categorias(
    limite: int = Query(100, ge=1, le=500),
    desplazamiento: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_usuario_actual),
):
    return catalogos.listar_categorias(db, limite, desplazamiento)


@router.post("/categorias", response_model=CategoriaSalida, status_code=201)
def crear_categoria(
    datos: CategoriaCrear,
    db: Session = Depends(get_db),
    _: Usuario = Depends(require_roles("administrador")),
):
    return catalogos.crear_categoria(db, datos)


@router.put("/categorias/{categoria_id}", response_model=CategoriaSalida)
def actualizar_categoria(
    categoria_id: int,
    datos: CategoriaActualizar,
    db: Session = Depends(get_db),
    _: Usuario = Depends(require_roles("administrador")),
):
    return catalogos.actualizar_categoria(db, categoria_id, datos)


# --- Unidades ---------------------------------------------------------------

@router.get("/unidades", response_model=list[UnidadSalida])
def listar_unidades(
    limite: int = Query(100, ge=1, le=500),
    desplazamiento: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_usuario_actual),
):
    return catalogos.listar_unidades(db, limite, desplazamiento)


@router.post("/unidades", response_model=UnidadSalida, status_code=201)
def crear_unidad(
    datos: UnidadCrear,
    db: Session = Depends(get_db),
    _: Usuario = Depends(require_roles("administrador")),
):
    return catalogos.crear_unidad(db, datos)


@router.put("/unidades/{unidad_id}", response_model=UnidadSalida)
def actualizar_unidad(
    unidad_id: int,
    datos: UnidadActualizar,
    db: Session = Depends(get_db),
    _: Usuario = Depends(require_roles("administrador")),
):
    return catalogos.actualizar_unidad(db, unidad_id, datos)


# --- Bodegas ----------------------------------------------------------------

@router.get("/bodegas", response_model=list[BodegaSalida])
def listar_bodegas(
    limite: int = Query(100, ge=1, le=500),
    desplazamiento: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_usuario_actual),
):
    return catalogos.listar_bodegas(db, limite, desplazamiento)


@router.post("/bodegas", response_model=BodegaSalida, status_code=201)
def crear_bodega(
    datos: BodegaCrear,
    db: Session = Depends(get_db),
    _: Usuario = Depends(require_roles("administrador")),
):
    return catalogos.crear_bodega(db, datos)


@router.put("/bodegas/{bodega_id}", response_model=BodegaSalida)
def actualizar_bodega(
    bodega_id: int,
    datos: BodegaActualizar,
    db: Session = Depends(get_db),
    _: Usuario = Depends(require_roles("administrador")),
):
    return catalogos.actualizar_bodega(db, bodega_id, datos)


@router.get("/bodegas/{bodega_id}/existencias", response_model=list[ExistenciaBodegaSalida])
def existencias_bodega(
    bodega_id: int,
    categoriaId: int | None = None,
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_usuario_actual),
):
    return catalogos.existencias_bodega(db, bodega_id, categoriaId)
