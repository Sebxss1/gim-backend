"""Auditoría: registro de eventos y consulta (solo administrador)."""
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.movimiento import Auditoria
from app.tiempo import ahora, limites_fecha


def registrar(db: Session, usuario_id: int | None, accion: str, detalle: str) -> None:
    """Agrega un evento de auditoría dentro de la transacción en curso."""
    db.add(Auditoria(usuario_id=usuario_id, accion=accion, detalle=detalle, fecha=ahora()))


def listar(
    db: Session,
    desde: date | None,
    hasta: date | None,
    usuario_id: int | None,
    accion: str | None,
    limite: int,
    desplazamiento: int,
) -> list[Auditoria]:
    inicio, fin = limites_fecha(desde, hasta)
    consulta = select(Auditoria)
    if inicio is not None:
        consulta = consulta.where(Auditoria.fecha >= inicio)
    if fin is not None:
        consulta = consulta.where(Auditoria.fecha <= fin)
    if usuario_id is not None:
        consulta = consulta.where(Auditoria.usuario_id == usuario_id)
    if accion is not None:
        consulta = consulta.where(Auditoria.accion == accion)
    consulta = consulta.order_by(Auditoria.fecha.desc(), Auditoria.id.desc())
    return list(db.scalars(consulta.limit(limite).offset(desplazamiento)).all())
