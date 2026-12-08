"""Catálogos: categorías, unidades y bodegas, con reglas de desactivación."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.exceptions import DuplicadoError, EnUsoError, NoEncontradoError
from app.models.catalogo import Bodega, Categoria, Unidad
from app.models.producto import Existencia, Producto
from app.schemas.catalogos import (
    BodegaActualizar,
    BodegaCrear,
    CategoriaActualizar,
    CategoriaCrear,
    UnidadActualizar,
    UnidadCrear,
)


def _obtener(db: Session, modelo, registro_id: int, etiqueta: str):
    registro = db.get(modelo, registro_id)
    if registro is None:
        raise NoEncontradoError(f"{etiqueta} no encontrada.")
    return registro


def _nombre_unico(db: Session, modelo, nombre: str, excluir_id: int | None = None) -> None:
    consulta = select(modelo).where(modelo.nombre == nombre)
    if excluir_id is not None:
        consulta = consulta.where(modelo.id != excluir_id)
    if db.scalar(consulta) is not None:
        raise DuplicadoError("Ya existe un registro con ese nombre.")


def _aplicar_cambios(registro, cambios: dict) -> None:
    for campo, valor in cambios.items():
        setattr(registro, campo, valor)


# --- Categorías -----------------------------------------------------------

def listar_categorias(db: Session, limite: int, desplazamiento: int) -> list[Categoria]:
    consulta = select(Categoria).order_by(Categoria.id)
    return list(db.scalars(consulta.limit(limite).offset(desplazamiento)).all())


def crear_categoria(db: Session, datos: CategoriaCrear) -> Categoria:
    _nombre_unico(db, Categoria, datos.nombre)
    categoria = Categoria(nombre=datos.nombre)
    db.add(categoria)
    db.commit()
    db.refresh(categoria)
    return categoria


def actualizar_categoria(
    db: Session, categoria_id: int, datos: CategoriaActualizar
) -> Categoria:
    categoria = _obtener(db, Categoria, categoria_id, "Categoría")
    cambios = datos.model_dump(exclude_unset=True)
    if "nombre" in cambios:
        _nombre_unico(db, Categoria, cambios["nombre"], excluir_id=categoria.id)
    _aplicar_cambios(categoria, cambios)
    db.commit()
    db.refresh(categoria)
    return categoria


# --- Unidades -------------------------------------------------------------

def listar_unidades(db: Session, limite: int, desplazamiento: int) -> list[Unidad]:
    consulta = select(Unidad).order_by(Unidad.id)
    return list(db.scalars(consulta.limit(limite).offset(desplazamiento)).all())


def crear_unidad(db: Session, datos: UnidadCrear) -> Unidad:
    _nombre_unico(db, Unidad, datos.nombre)
    unidad = Unidad(nombre=datos.nombre, abreviatura=datos.abreviatura)
    db.add(unidad)
    db.commit()
    db.refresh(unidad)
    return unidad


def actualizar_unidad(db: Session, unidad_id: int, datos: UnidadActualizar) -> Unidad:
    unidad = _obtener(db, Unidad, unidad_id, "Unidad")
    cambios = datos.model_dump(exclude_unset=True)
    if "nombre" in cambios:
        _nombre_unico(db, Unidad, cambios["nombre"], excluir_id=unidad.id)
    if cambios.get("activo") is False and unidad.activo:
        usados = db.scalar(
            select(func.count(Producto.id)).where(
                Producto.unidad_id == unidad.id, Producto.activo.is_(True)
            )
        )
        if usados:
            raise EnUsoError(
                "No se puede desactivar una unidad usada por productos activos."
            )
    _aplicar_cambios(unidad, cambios)
    db.commit()
    db.refresh(unidad)
    return unidad


# --- Bodegas --------------------------------------------------------------

def listar_bodegas(db: Session, limite: int, desplazamiento: int) -> list[Bodega]:
    consulta = select(Bodega).order_by(Bodega.id)
    return list(db.scalars(consulta.limit(limite).offset(desplazamiento)).all())


def crear_bodega(db: Session, datos: BodegaCrear) -> Bodega:
    _nombre_unico(db, Bodega, datos.nombre)
    bodega = Bodega(nombre=datos.nombre, ubicacion=datos.ubicacion)
    db.add(bodega)
    db.commit()
    db.refresh(bodega)
    return bodega


def actualizar_bodega(db: Session, bodega_id: int, datos: BodegaActualizar) -> Bodega:
    bodega = _obtener(db, Bodega, bodega_id, "Bodega")
    cambios = datos.model_dump(exclude_unset=True)
    if "nombre" in cambios:
        _nombre_unico(db, Bodega, cambios["nombre"], excluir_id=bodega.id)
    if cambios.get("activo") is False and bodega.activo:
        total = db.scalar(
            select(func.coalesce(func.sum(Existencia.cantidad), 0)).where(
                Existencia.bodega_id == bodega.id
            )
        )
        if total > 0:
            raise EnUsoError(
                "No se puede desactivar una bodega con existencias mayores que cero."
            )
    _aplicar_cambios(bodega, cambios)
    db.commit()
    db.refresh(bodega)
    return bodega


def existencias_bodega(
    db: Session, bodega_id: int, categoria_id: int | None
) -> list[Existencia]:
    _obtener(db, Bodega, bodega_id, "Bodega")
    consulta = (
        select(Existencia)
        .join(Producto, Existencia.producto_id == Producto.id)
        .where(Existencia.bodega_id == bodega_id)
    )
    if categoria_id is not None:
        consulta = consulta.where(Producto.categoria_id == categoria_id)
    consulta = consulta.order_by(Existencia.producto_id)
    return list(db.scalars(consulta).all())
