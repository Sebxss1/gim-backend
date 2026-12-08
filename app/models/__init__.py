"""Modelos ORM: importar este paquete registra todas las tablas en Base."""
from app.models.usuario import Usuario
from app.models.catalogo import Bodega, Categoria, Unidad
from app.models.producto import Existencia, Producto
from app.models.proveedor import ProductoProveedor, Proveedor
from app.models.entrada import Entrada, EntradaDetalle
from app.models.salida import Salida, SalidaDetalle
from app.models.movimiento import (
    Auditoria,
    Conteo,
    ConteoDetalle,
    Movimiento,
    Traslado,
)

__all__ = [
    "Usuario",
    "Categoria",
    "Unidad",
    "Bodega",
    "Producto",
    "Existencia",
    "Proveedor",
    "ProductoProveedor",
    "Entrada",
    "EntradaDetalle",
    "Salida",
    "SalidaDetalle",
    "Movimiento",
    "Traslado",
    "Conteo",
    "ConteoDetalle",
    "Auditoria",
]
