"""Tablas salidas y salida_detalle."""
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.producto import Producto
from app.tiempo import ahora


class Salida(Base):
    __tablename__ = "salidas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    bodega_id: Mapped[int] = mapped_column(
        ForeignKey("bodegas.id"), nullable=False, index=True
    )
    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id"), nullable=False, index=True
    )
    fecha: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=ahora)
    # Valores permitidos: venta | consumo | merma | devolucion_proveedor
    motivo: Mapped[str] = mapped_column(String(25), nullable=False)
    documento: Mapped[str | None] = mapped_column(String(60), nullable=True)
    # Valores permitidos: confirmada | anulada (valida la API)
    estado: Mapped[str] = mapped_column(
        String(15),
        nullable=False,
        default="confirmada",
        server_default=text("'confirmada'"),
    )
    total: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal(0), server_default=text("0")
    )
    motivo_anulacion: Mapped[str | None] = mapped_column(String(255), nullable=True)
    anulada_por: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id"), nullable=True, index=True
    )
    anulada_en: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    lineas: Mapped[list["SalidaDetalle"]] = relationship(
        back_populates="salida", order_by="SalidaDetalle.id"
    )


class SalidaDetalle(Base):
    __tablename__ = "salida_detalle"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    salida_id: Mapped[int] = mapped_column(
        ForeignKey("salidas.id"), nullable=False, index=True
    )
    producto_id: Mapped[int] = mapped_column(
        ForeignKey("productos.id"), nullable=False, index=True
    )
    cantidad: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    costo_unitario: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)

    salida: Mapped[Salida] = relationship(back_populates="lineas")
    producto: Mapped[Producto] = relationship()

    @property
    def producto_nombre(self) -> str:
        return self.producto.nombre
