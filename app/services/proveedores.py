"""Proveedores: CRUD, asociación de productos y compras (entradas)."""
from datetime import date

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.exceptions import DuplicadoError, NoEncontradoError
from app.models.entrada import Entrada
from app.models.producto import Producto
from app.models.proveedor import ProductoProveedor, Proveedor
from app.schemas.proveedores import (
    AsociacionCrear,
    ProveedorActualizar,
    ProveedorCrear,
)
from app.tiempo import limites_fecha


def obtener(db: Session, proveedor_id: int) -> Proveedor:
    proveedor = db.get(Proveedor, proveedor_id)
    if proveedor is None:
        raise NoEncontradoError("Proveedor no encontrado.")
    return proveedor


def listar(
    db: Session, buscar: str | None, limite: int, desplazamiento: int
) -> list[Proveedor]:
    consulta = select(Proveedor)
    if buscar:
        patron = f"%{buscar}%"
        consulta = consulta.where(
            or_(Proveedor.nombre.ilike(patron), Proveedor.nit.ilike(patron))
        )
    consulta = consulta.order_by(Proveedor.id)
    return list(db.scalars(consulta.limit(limite).offset(desplazamiento)).all())


def _nit_unico(db: Session, nit: str, excluir_id: int | None = None) -> None:
    consulta = select(Proveedor).where(Proveedor.nit == nit)
    if excluir_id is not None:
        consulta = consulta.where(Proveedor.id != excluir_id)
    if db.scalar(consulta) is not None:
        raise DuplicadoError("Ya existe un proveedor con ese NIT.")


def crear(db: Session, datos: ProveedorCrear) -> Proveedor:
    _nit_unico(db, datos.nit)
    proveedor = Proveedor(**datos.model_dump())
    db.add(proveedor)
    db.commit()
    db.refresh(proveedor)
    return proveedor


def actualizar(db: Session, proveedor_id: int, datos: ProveedorActualizar) -> Proveedor:
    proveedor = obtener(db, proveedor_id)
    cambios = datos.model_dump(exclude_unset=True)
    if "nit" in cambios and cambios["nit"] != proveedor.nit:
        _nit_unico(db, cambios["nit"], excluir_id=proveedor.id)
    for campo, valor in cambios.items():
        setattr(proveedor, campo, valor)
    db.commit()
    db.refresh(proveedor)
    return proveedor


def asociar_producto(
    db: Session, proveedor_id: int, datos: AsociacionCrear
) -> ProductoProveedor:
    """Crea la asociación producto-proveedor o actualiza su costo."""
    obtener(db, proveedor_id)
    if db.get(Producto, datos.producto_id) is None:
        raise NoEncontradoError("Producto no encontrado.")
    asociacion = db.get(ProductoProveedor, (datos.producto_id, proveedor_id))
    if asociacion is None:
        asociacion = ProductoProveedor(
            producto_id=datos.producto_id,
            proveedor_id=proveedor_id,
            costo_referencia=datos.costo_referencia,
        )
        db.add(asociacion)
    else:
        asociacion.costo_referencia = datos.costo_referencia
    db.commit()
    db.refresh(asociacion)
    return asociacion


def compras(
    db: Session,
    proveedor_id: int,
    desde: date | None,
    hasta: date | None,
    limite: int,
    desplazamiento: int,
) -> list[Entrada]:
    obtener(db, proveedor_id)
    inicio, fin = limites_fecha(desde, hasta)
    consulta = select(Entrada).where(Entrada.proveedor_id == proveedor_id)
    if inicio is not None:
        consulta = consulta.where(Entrada.fecha >= inicio)
    if fin is not None:
        consulta = consulta.where(Entrada.fecha <= fin)
    consulta = consulta.order_by(Entrada.fecha.desc(), Entrada.id.desc())
    return list(db.scalars(consulta.limit(limite).offset(desplazamiento)).all())
