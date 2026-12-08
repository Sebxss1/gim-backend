"""Datos de ejemplo: python -m app.seed

Crea las tablas y, si la base está vacía, inserta usuarios, catálogos,
productos, proveedores y una entrada inicial confirmada usando el service
de entradas (stock, costo promedio y kardex quedan coherentes).

Ejecutable varias veces sin duplicar datos (idempotente).
La clave Admin1234 del administrador es SOLO para desarrollo.
"""
from decimal import Decimal

from sqlalchemy import func, select

from app.database import Base, SessionLocal, engine
import app.models  # noqa: F401  (registra todas las tablas en Base)
from app.models.catalogo import Bodega, Categoria, Unidad
from app.models.producto import Producto
from app.models.proveedor import Proveedor
from app.models.usuario import Usuario
from app.schemas.entradas import EntradaCrear, LineaEntradaCrear
from app.security import hash_clave
from app.services import entradas
from app.tiempo import ahora


def _crear_usuarios(db) -> Usuario:
    admin = Usuario(
        nombre="Administrador GIM",
        correo="admin@gim.com",
        clave_hash=hash_clave("Admin1234"),  # solo para desarrollo
        rol="administrador",
    )
    bodeguero = Usuario(
        nombre="Bodeguero GIM",
        correo="bodeguero@gim.com",
        clave_hash=hash_clave("Bodega1234"),
        rol="bodeguero",
    )
    consulta = Usuario(
        nombre="Consulta GIM",
        correo="consulta@gim.com",
        clave_hash=hash_clave("Consulta1234"),
        rol="consulta",
    )
    db.add_all([admin, bodeguero, consulta])
    db.flush()
    return admin


def main() -> None:
    Base.metadata.create_all(engine)
    db = SessionLocal()
    try:
        if db.scalar(select(func.count(Usuario.id))) > 0:
            print("La base ya tiene datos: no se insertó nada (seed idempotente).")
            return
        admin = _crear_usuarios(db)

        categorias = [
            Categoria(nombre="Herramientas"),
            Categoria(nombre="Repuestos"),
            Categoria(nombre="Insumos"),
        ]
        unidades = [
            Unidad(nombre="Unidad", abreviatura="und"),
            Unidad(nombre="Kilogramo", abreviatura="kg"),
            Unidad(nombre="Litro", abreviatura="L"),
        ]
        bodegas = [
            Bodega(nombre="Bodega Principal", ubicacion="Sede Norte"),
            Bodega(nombre="Bodega Secundaria", ubicacion="Sede Sur"),
        ]
        db.add_all(categorias + unidades + bodegas)
        db.flush()

        productos = [
            Producto(sku="SKU-001", nombre="Martillo de acero", categoria_id=categorias[0].id,
                     unidad_id=unidades[0].id, precio_venta=Decimal("25.00"), stock_minimo=Decimal("5")),
            Producto(sku="SKU-002", nombre="Destornillador de estrella", categoria_id=categorias[0].id,
                     unidad_id=unidades[0].id, precio_venta=Decimal("12.50"), stock_minimo=Decimal("5")),
            Producto(sku="SKU-003", nombre="Guantes de seguridad", categoria_id=categorias[1].id,
                     unidad_id=unidades[0].id, precio_venta=Decimal("8.00"), stock_minimo=Decimal("10")),
            Producto(sku="SKU-004", nombre="Cable eléctrico por metro", categoria_id=categorias[1].id,
                     unidad_id=unidades[0].id, precio_venta=Decimal("3.20"), stock_minimo=Decimal("20")),
            Producto(sku="SKU-005", nombre="Pintura blanca", categoria_id=categorias[2].id,
                     unidad_id=unidades[2].id, precio_venta=Decimal("30.00"), stock_minimo=Decimal("4")),
        ]
        proveedores = [
            Proveedor(nombre="Distribuidora Andina", nit="900123456-1",
                      contacto="Laura Gómez", telefono="3001234567", correo="ventas@andina.com"),
            Proveedor(nombre="Suministros del Valle", nit="900987654-2",
                      contacto="Carlos Ruiz", telefono="3109876543", correo="pedidos@valle.com"),
        ]
        db.add_all(productos + proveedores)
        db.flush()

        # Entrada inicial confirmada con el service real: stock, costo
        # promedio y kardex quedan coherentes desde el primer día.
        entrada = entradas.crear(
            db,
            EntradaCrear(
                proveedor_id=proveedores[0].id,
                bodega_id=bodegas[0].id,
                documento="FACT-0001",
                confirmar=True,
                lineas=[
                    LineaEntradaCrear(producto_id=productos[0].id, cantidad=Decimal("20"), costo_unitario=Decimal("15.00")),
                    LineaEntradaCrear(producto_id=productos[1].id, cantidad=Decimal("15"), costo_unitario=Decimal("7.50")),
                    LineaEntradaCrear(producto_id=productos[2].id, cantidad=Decimal("50"), costo_unitario=Decimal("4.00")),
                    LineaEntradaCrear(producto_id=productos[3].id, cantidad=Decimal("100"), costo_unitario=Decimal("1.80")),
                    LineaEntradaCrear(producto_id=productos[4].id, cantidad=Decimal("10"), costo_unitario=Decimal("18.00")),
                ],
            ),
            admin,
        )
        print(f"Seed completado: entrada inicial {entrada.id} ({entrada.estado}) creada el {ahora()}.")
        print("Usuarios: admin@gim.com / Admin1234 (solo desarrollo), "
              "bodeguero@gim.com / Bodega1234, consulta@gim.com / Consulta1234.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
