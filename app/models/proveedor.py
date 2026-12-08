"""Tablas proveedores y producto_proveedor (clave compuesta)."""
from decimal import Decimal

from sqlalchemy import Boolean, ForeignKey, Integer, Numeric, String, text, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.producto import Producto


class Proveedor(Base):
    __tablename__ = "proveedores"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nombre: Mapped[str] = mapped_column(String(120), nullable=False)
    nit: Mapped[str] = mapped_column(String(30), nullable=False, unique=True)
    contacto: Mapped[str | None] = mapped_column(String(120), nullable=True)
    telefono: Mapped[str | None] = mapped_column(String(30), nullable=True)
    correo: Mapped[str | None] = mapped_column(String(160), nullable=True)
    activo: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )

    asociaciones: Mapped[list["ProductoProveedor"]] = relationship(
        back_populates="proveedor"
    )


class ProductoProveedor(Base):
    __tablename__ = "producto_proveedor"

    producto_id: Mapped[int] = mapped_column(
        ForeignKey("productos.id"), primary_key=True
    )
    proveedor_id: Mapped[int] = mapped_column(
        ForeignKey("proveedores.id"), primary_key=True, index=True
    )
    costo_referencia: Mapped[Decimal] = mapped_column(
        Numeric(14, 4), nullable=False, default=Decimal(0), server_default=text("0")
    )

    producto: Mapped[Producto] = relationship()
    proveedor: Mapped[Proveedor] = relationship(back_populates="asociaciones")

    @property
    def producto_sku(self) -> str:
        return self.producto.sku

    @property
    def producto_nombre(self) -> str:
        return self.producto.nombre
