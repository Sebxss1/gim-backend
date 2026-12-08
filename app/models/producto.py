"""Tablas productos y existencias (clave compuesta producto + bodega)."""
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Integer,
    Numeric,
    String,
    text,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.catalogo import Bodega, Categoria, Unidad


class Producto(Base):
    __tablename__ = "productos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sku: Mapped[str] = mapped_column(String(40), nullable=False, unique=True)
    nombre: Mapped[str] = mapped_column(String(120), nullable=False)
    descripcion: Mapped[str | None] = mapped_column(String(255), nullable=True)
    categoria_id: Mapped[int] = mapped_column(
        ForeignKey("categorias.id"), nullable=False, index=True
    )
    unidad_id: Mapped[int] = mapped_column(
        ForeignKey("unidades.id"), nullable=False, index=True
    )
    costo_promedio: Mapped[Decimal] = mapped_column(
        Numeric(14, 4), nullable=False, default=Decimal(0), server_default=text("0")
    )
    precio_venta: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal(0), server_default=text("0")
    )
    stock_minimo: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), nullable=False, default=Decimal(0), server_default=text("0")
    )
    activo: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )

    categoria: Mapped[Categoria] = relationship()
    unidad: Mapped[Unidad] = relationship()
    existencias: Mapped[list["Existencia"]] = relationship(back_populates="producto")

    @property
    def stock_total(self) -> Decimal:
        """Suma de las existencias del producto en todas las bodegas."""
        return sum((e.cantidad for e in self.existencias), Decimal(0))


class Existencia(Base):
    __tablename__ = "existencias"
    __table_args__ = (
        CheckConstraint("cantidad >= 0", name="ck_existencias_cantidad_no_negativa"),
    )

    producto_id: Mapped[int] = mapped_column(
        ForeignKey("productos.id"), primary_key=True
    )
    bodega_id: Mapped[int] = mapped_column(
        ForeignKey("bodegas.id"), primary_key=True, index=True
    )
    cantidad: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), nullable=False, default=Decimal(0), server_default=text("0")
    )

    producto: Mapped[Producto] = relationship(back_populates="existencias")
    bodega: Mapped[Bodega] = relationship()

    # Propiedades de apoyo para serializar con from_attributes.
    @property
    def sku(self) -> str:
        return self.producto.sku

    @property
    def nombre(self) -> str:
        return self.producto.nombre

    @property
    def bodega_nombre(self) -> str:
        return self.bodega.nombre
