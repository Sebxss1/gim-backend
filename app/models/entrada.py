"""Tablas entradas y entrada_detalle."""
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.producto import Producto
from app.tiempo import ahora


class Entrada(Base):
    __tablename__ = "entradas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    proveedor_id: Mapped[int] = mapped_column(
        ForeignKey("proveedores.id"), nullable=False, index=True
    )
    bodega_id: Mapped[int] = mapped_column(
        ForeignKey("bodegas.id"), nullable=False, index=True
    )
    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id"), nullable=False, index=True
    )
    fecha: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=ahora)
    documento: Mapped[str | None] = mapped_column(String(60), nullable=True)
    # Valores permitidos: borrador | confirmada | anulada (valida la API)
    estado: Mapped[str] = mapped_column(
        String(15), nullable=False, default="borrador", server_default=text("'borrador'")
    )
    total: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal(0), server_default=text("0")
    )
    motivo_anulacion: Mapped[str | None] = mapped_column(String(255), nullable=True)
    anulada_por: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id"), nullable=True, index=True
    )
    anulada_en: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    lineas: Mapped[list["EntradaDetalle"]] = relationship(
        back_populates="entrada", order_by="EntradaDetalle.id"
    )


class EntradaDetalle(Base):
    __tablename__ = "entrada_detalle"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entrada_id: Mapped[int] = mapped_column(
        ForeignKey("entradas.id"), nullable=False, index=True
    )
    producto_id: Mapped[int] = mapped_column(
        ForeignKey("productos.id"), nullable=False, index=True
    )
    cantidad: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    costo_unitario: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)

    entrada: Mapped[Entrada] = relationship(back_populates="lineas")
    producto: Mapped[Producto] = relationship()

    @property
    def producto_nombre(self) -> str:
        return self.producto.nombre
