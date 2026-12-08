"""Productos: CRUD, filtros y detalle con existencias por bodega."""
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.exceptions import DuplicadoError, EnUsoError, NoEncontradoError
from app.models.catalogo import Categoria, Unidad
from app.models.movimiento import Movimiento
from app.models.producto import Existencia, Producto
from app.schemas.productos import (
    ProductoActualizar,
    ProductoCrear,
    ProductoResumen,
    ProductoSalida,
)


def stock_por_producto():
    return (
        select(
            Existencia.producto_id.label("producto_id"),
            func.sum(Existencia.cantidad).label("stock"),
        )
        .group_by(Existencia.producto_id)
        .subquery()
    )


def obtener(db: Session, producto_id: int) -> Producto:
    producto = db.get(Producto, producto_id)
    if producto is None:
        raise NoEncontradoError("Producto no encontrado.")
    return producto


def listar(
    db: Session,
    buscar: str | None,
    categoria_id: int | None,
    activo: bool | None,
    limite: int,
    desplazamiento: int,
    bajo_minimo: bool = False,
) -> list[ProductoResumen]:
    stock = stock_por_producto()
    stock_total = func.coalesce(stock.c.stock, 0)
    consulta = select(Producto, stock_total).outerjoin(
        stock, stock.c.producto_id == Producto.id
    )
    if buscar:
        patron = f"%{buscar}%"
        consulta = consulta.where(
            or_(Producto.sku.ilike(patron), Producto.nombre.ilike(patron))
        )
    if categoria_id is not None:
        consulta = consulta.where(Producto.categoria_id == categoria_id)
    if activo is not None:
        consulta = consulta.where(Producto.activo.is_(activo))
    if bajo_minimo:
        consulta = consulta.where(
            Producto.activo.is_(True), stock_total <= Producto.stock_minimo
        )
    consulta = consulta.order_by(Producto.id)
    return [
        ProductoResumen(
            **ProductoSalida.model_validate(producto).model_dump(), stock_total=total
        )
        for producto, total in db.execute(consulta.limit(limite).offset(desplazamiento))
    ]


def _sku_unico(db: Session, sku: str, excluir_id: int | None = None) -> None:
    consulta = select(Producto).where(Producto.sku == sku)
    if excluir_id is not None:
        consulta = consulta.where(Producto.id != excluir_id)
    if db.scalar(consulta) is not None:
        raise DuplicadoError("Ya existe un producto con ese SKU.")


def _validar_catalogos(db: Session, categoria_id: int | None, unidad_id: int | None) -> None:
    if categoria_id is not None and db.get(Categoria, categoria_id) is None:
        raise NoEncontradoError("Categoría no encontrada.")
    if unidad_id is not None and db.get(Unidad, unidad_id) is None:
        raise NoEncontradoError("Unidad no encontrada.")


def crear(db: Session, datos: ProductoCrear) -> Producto:
    _sku_unico(db, datos.sku)
    _validar_catalogos(db, datos.categoria_id, datos.unidad_id)
    producto = Producto(**datos.model_dump())
    db.add(producto)
    db.commit()
    db.refresh(producto)
    return producto


def actualizar(db: Session, producto_id: int, datos: ProductoActualizar) -> Producto:
    producto = obtener(db, producto_id)
    cambios = datos.model_dump(exclude_unset=True)
    if "sku" in cambios and cambios["sku"] != producto.sku:
        con_movimientos = db.scalar(
            select(func.count(Movimiento.id)).where(Movimiento.producto_id == producto.id)
        )
        if con_movimientos:
            raise EnUsoError(
                "No se puede cambiar el SKU de un producto con movimientos."
            )
        _sku_unico(db, cambios["sku"], excluir_id=producto.id)
    _validar_catalogos(db, cambios.get("categoria_id"), cambios.get("unidad_id"))
    for campo, valor in cambios.items():
        setattr(producto, campo, valor)
    db.commit()
    db.refresh(producto)
    return producto
