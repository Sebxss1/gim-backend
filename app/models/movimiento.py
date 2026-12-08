"""Tablas movimientos, traslados, conteos, conteo_detalle y auditoria."""
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.producto import Producto
from app.tiempo import ahora


class Movimiento(Base):
    __tablename__ = "movimientos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    producto_id: Mapped[int] = mapped_column(
        ForeignKey("productos.id"), nullable=False, index=True
    )
    bodega_id: Mapped[int] = mapped_column(
        ForeignKey("bodegas.id"), nullable=False, index=True
    )
    # entrada | salida | traslado_salida | traslado_entrada | ajuste |
    # anulacion_entrada | anulacion_salida
    tipo: Mapped[str] = mapped_column(String(20), nullable=False)
    # Con signo: positiva suma, negativa resta.
    cantidad: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    costo_unitario: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    saldo_bodega: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    saldo_total: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    fecha: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=ahora, index=True
    )
    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id"), nullable=False, index=True
    )
    documento_tipo: Mapped[str | None] = mapped_column(String(20), nullable=True)
    documento_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    observacion: Mapped[str | None] = mapped_column(String(255), nullable=True)


class Traslado(Base):
    __tablename__ = "traslados"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    producto_id: Mapped[int] = mapped_column(
        ForeignKey("productos.id"), nullable=False, index=True
    )
    bodega_origen_id: Mapped[int] = mapped_column(
        ForeignKey("bodegas.id"), nullable=False, index=True
    )
    bodega_destino_id: Mapped[int] = mapped_column(
        ForeignKey("bodegas.id"), nullable=False, index=True
    )
    cantidad: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id"), nullable=False, index=True
    )
    fecha: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=ahora)
    observacion: Mapped[str | None] = mapped_column(String(255), nullable=True)


class Conteo(Base):
    __tablename__ = "conteos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    bodega_id: Mapped[int] = mapped_column(
        ForeignKey("bodegas.id"), nullable=False, index=True
    )
    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id"), nullable=False, index=True
    )
    fecha: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=ahora)
    # Valores permitidos: pendiente | aprobado | anulado (valida la API)
    estado: Mapped[str] = mapped_column(
        String(15),
        nullable=False,
        default="pendiente",
        server_default=text("'pendiente'"),
    )
    aprobado_por: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id"), nullable=True, index=True
    )
    aprobado_en: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    motivo_ajuste: Mapped[str | None] = mapped_column(String(255), nullable=True)

    lineas: Mapped[list["ConteoDetalle"]] = relationship(
        back_populates="conteo", order_by="ConteoDetalle.id"
    )


class ConteoDetalle(Base):
    __tablename__ = "conteo_detalle"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conteo_id: Mapped[int] = mapped_column(
        ForeignKey("conteos.id"), nullable=False, index=True
    )
    producto_id: Mapped[int] = mapped_column(
        ForeignKey("productos.id"), nullable=False, index=True
    )
    cantidad_sistema: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    cantidad_contada: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    diferencia: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)

    conteo: Mapped[Conteo] = relationship(back_populates="lineas")
    producto: Mapped[Producto] = relationship()

    @property
    def producto_nombre(self) -> str:
        return self.producto.nombre


class Auditoria(Base):
    __tablename__ = "auditoria"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    usuario_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id"), nullable=True, index=True
    )
    accion: Mapped[str] = mapped_column(String(40), nullable=False)
    detalle: Mapped[str] = mapped_column(String(500), nullable=False)
    fecha: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=ahora, index=True
    )
