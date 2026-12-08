# Modelo de datos – GIM (PostgreSQL)

Base de datos: **PostgreSQL en Neon**.
Nombres de tablas y columnas en español, sin tildes, `snake_case`.
Todas las tablas tienen `id` entero autoincremental, salvo las de clave compuesta
(`existencias`, `producto_proveedor`). Todas las claves foráneas tienen índice.
El DDL completo está en [`../sql/schema.sql`](../sql/schema.sql) (generado con
`python -m app.export_schema`).

Fechas y horas: `DATETIME` naive con **hora de Colombia (UTC-5 fijo)**, asignada
siempre por el servidor (`app/tiempo.py`). El cliente nunca envía fechas (RN-10).

## Tablas

### usuarios
| Columna | Tipo | Notas |
|---|---|---|
| id | INT PK AI | |
| nombre | VARCHAR(120) | obligatorio |
| correo | VARCHAR(160) | **único** |
| clave_hash | VARCHAR(120) | bcrypt; nunca se expone ni se registra |
| rol | VARCHAR(20) | `administrador` \| `bodeguero` \| `consulta` (valida la API) |
| activo | BOOL | por defecto 1 |
| intentos_fallidos | INT | por defecto 0; se reinicia con login correcto |
| bloqueado_hasta | DATETIME | nullable; bloqueo de 10 minutos tras 5 fallos |
| creado_en | DATETIME | lo asigna el servidor |

### categorias
`id` PK AI, `nombre` VARCHAR(80) **único**, `activo` BOOL (def. 1).

### unidades
`id` PK AI, `nombre` VARCHAR(80) **único**, `abreviatura` VARCHAR(10), `activo` BOOL (def. 1).
No se desactiva una unidad usada por productos activos.

### bodegas
`id` PK AI, `nombre` VARCHAR(80) **único**, `ubicacion` VARCHAR(160) nullable, `activo` BOOL (def. 1).
No se desactiva una bodega con existencias > 0.

### productos
| Columna | Tipo | Notas |
|---|---|---|
| id | INT PK AI | |
| sku | VARCHAR(40) | **único** (RN-06); no cambia si el producto tiene movimientos |
| nombre | VARCHAR(120) | obligatorio |
| descripcion | VARCHAR(255) | nullable |
| categoria_id | INT FK → categorias.id | índice |
| unidad_id | INT FK → unidades.id | índice |
| costo_promedio | DECIMAL(14,4) | inicia en 0; ponderado al confirmar entradas (RN-04) |
| precio_venta | DECIMAL(14,2) | por defecto 0 |
| stock_minimo | DECIMAL(14,3) | por defecto 0; alerta si stockTotal <= mínimo (RN-07) |
| activo | BOOL | def. 1; con historial se desactiva, no se elimina (RN-05) |

### existencias (clave compuesta)
| Columna | Tipo | Notas |
|---|---|---|
| producto_id | INT FK → productos.id | **PK** (parte 1) |
| bodega_id | INT FK → bodegas.id | **PK** (parte 2), índice |
| cantidad | DECIMAL(14,3) | def. 0, **CHECK cantidad >= 0** (RN-01) |

La existencia equivale a la suma de los movimientos del producto en la bodega (RN-03).
Se bloquea con `SELECT ... FOR UPDATE` (`with_for_update`) antes de modificarse (RN-09).

### proveedores
`id` PK AI, `nombre` VARCHAR(120), `nit` VARCHAR(30) **único** (RN-06),
`contacto` VARCHAR(120) null, `telefono` VARCHAR(30) null, `correo` VARCHAR(160) null,
`activo` BOOL def. 1.

### producto_proveedor (clave compuesta)
`producto_id` INT FK → productos.id (**PK**), `proveedor_id` INT FK → proveedores.id
(**PK**, índice), `costo_referencia` DECIMAL(14,4) def. 0.
La asociación se crea o se actualiza (upsert) desde `POST /proveedores/{id}/productos`.

### entradas
| Columna | Tipo | Notas |
|---|---|---|
| id | INT PK AI | |
| proveedor_id | INT FK → proveedores.id | índice |
| bodega_id | INT FK → bodegas.id | índice |
| usuario_id | INT FK → usuarios.id | índice; quien registra |
| fecha | DATETIME | servidor (RN-10) |
| documento | VARCHAR(60) | nullable (número de factura, etc.) |
| estado | VARCHAR(15) | `borrador` \| `confirmada` \| `anulada` |
| total | DECIMAL(14,2) | suma de cantidad × costo de las líneas |
| motivo_anulacion | VARCHAR(255) | nullable; mínimo 5 caracteres (RN-02) |
| anulada_por | INT FK → usuarios.id | nullable, índice |
| anulada_en | DATETIME | nullable |

### entrada_detalle
`id` PK AI, `entrada_id` FK → entradas.id (índice), `producto_id` FK → productos.id
(índice), `cantidad` DECIMAL(14,3) > 0, `costo_unitario` DECIMAL(14,4) >= 0.

### salidas
| Columna | Tipo | Notas |
|---|---|---|
| id | INT PK AI | |
| bodega_id | INT FK → bodegas.id | índice |
| usuario_id | INT FK → usuarios.id | índice |
| fecha | DATETIME | servidor |
| motivo | VARCHAR(25) | `venta` \| `consumo` \| `merma` \| `devolucion_proveedor` |
| documento | VARCHAR(60) | nullable |
| estado | VARCHAR(15) | `confirmada` \| `anulada` (nace confirmada) |
| total | DECIMAL(14,2) | suma de cantidad × costo promedio vigente (*) |
| motivo_anulacion | VARCHAR(255) | nullable, mínimo 5 caracteres |
| anulada_por | INT FK → usuarios.id | nullable, índice |
| anulada_en | DATETIME | nullable |

(*) Decisión documentada: el prompt no listaba `total` en salidas; se agregó por
simetría con entradas y porque el detalle ya guarda el costo despachado.
Las líneas repetidas del mismo producto se suman antes de validar y se guardan
agrupadas en el detalle.

### salida_detalle
`id` PK AI, `salida_id` FK → salidas.id (índice), `producto_id` FK → productos.id
(índice), `cantidad` DECIMAL(14,3), `costo_unitario` DECIMAL(14,4)
(costo promedio vigente al despachar).

### movimientos
| Columna | Tipo | Notas |
|---|---|---|
| id | INT PK AI | |
| producto_id | INT FK → productos.id | índice |
| bodega_id | INT FK → bodegas.id | índice |
| tipo | VARCHAR(20) | `entrada` \| `salida` \| `traslado_salida` \| `traslado_entrada` \| `ajuste` \| `anulacion_entrada` \| `anulacion_salida` \| `anulacion_ajuste` |
| cantidad | DECIMAL(14,3) | **con signo**: positiva suma, negativa resta |
| costo_unitario | DECIMAL(14,4) | nullable |
| saldo_bodega | DECIMAL(14,3) | existencia en la bodega tras el movimiento |
| saldo_total | DECIMAL(14,3) | existencia total del producto tras el movimiento |
| fecha | DATETIME | servidor, índice |
| usuario_id | INT FK → usuarios.id | índice |
| documento_tipo | VARCHAR(20) | `entrada` \| `salida` \| `traslado` \| `conteo` |
| documento_id | INT | id del documento origen (los dos movimientos de un traslado comparten el mismo) |
| observacion | VARCHAR(255) | nullable (motivo de anulación/ajuste, etc.) |

### traslados
`id` PK AI, `producto_id` FK (índice), `bodega_origen_id` FK → bodegas.id (índice),
`bodega_destino_id` FK → bodegas.id (índice), `cantidad` DECIMAL(14,3) > 0,
`usuario_id` FK (índice), `fecha` DATETIME, `observacion` VARCHAR(255) null.
Origen ≠ destino; ambas bodegas activas; cantidad <= existencia en origen.
Genera dos movimientos (`traslado_salida` y `traslado_entrada`) con el mismo
`documento_id`; el stock total del producto no cambia.

### conteos
`id` PK AI, `bodega_id` FK (índice), `usuario_id` FK (índice), `fecha` DATETIME,
`estado` VARCHAR(15) `pendiente` \| `aprobado` \| `anulado`, `aprobado_por` FK → usuarios.id
nullable (índice), `aprobado_en` DATETIME null, `motivo_ajuste` VARCHAR(255) null.

### conteo_detalle
`id` PK AI, `conteo_id` FK → conteos.id (índice), `producto_id` FK → productos.id
(índice), `cantidad_sistema` DECIMAL(14,3) (foto al crear el conteo),
`cantidad_contada` DECIMAL(14,3), `diferencia` DECIMAL(14,3) (contada − sistema).
Al aprobar, el ajuste se calcula contra la **existencia actual**, no contra la
foto antigua; la existencia queda igual a lo contado.

### auditoria
`id` PK AI, `usuario_id` FK → usuarios.id nullable (índice), `accion` VARCHAR(40),
`detalle` VARCHAR(500), `fecha` DATETIME (índice).
Acciones registradas: `login_bloqueado`, `usuario_creado`, `usuario_actualizado`
(cambio de rol o estado), `clave_restablecida`, `entrada_anulada`, `salida_anulada`,
`conteo_aprobado`, `traslado_creado`.

## Relaciones (resumen)

```
categorias 1──N productos N──1 unidades
productos 1──N existencias N──1 bodegas
productos N──N proveedores (tabla producto_proveedor, con costo_referencia)
proveedores 1──N entradas 1──N entrada_detalle N──1 productos
bodegas 1──N entradas / salidas / conteos / movimientos
usuarios 1──N entradas / salidas / traslados / conteos / movimientos / auditoria
entradas 1──N entrada_detalle        salidas 1──N salida_detalle
conteos 1──N conteo_detalle          productos 1──N movimientos
```

## Notas de reglas de negocio

- **RN-01** stock nunca negativo: validación en services + CHECK en `existencias`.
- **RN-02** los documentos confirmados no se editan: se anulan con motivo
  (mínimo 5 caracteres) y solo el administrador. No existe ningún DELETE.
- **RN-03** todo cambio de existencias genera movimientos; la existencia es la
  suma de ellos. El `saldoFinal` del kardex siempre coincide con la existencia.
- **RN-04** costo promedio ponderado al confirmar entradas:
  `costoNuevo = (stockTotal × costoActual + cantidad × costoEntrada) / (stockTotal + cantidad)`.
  **Al anular una entrada NO se recalcula el costo promedio** (el stock se
  revierte al costo guardado en el detalle, pero el promedio queda como estaba).
  Las salidas despachan al costo promedio vigente y tampoco lo modifican.
- **RN-05** nada con historial se elimina: se desactiva (`activo = false`).
- **RN-06** SKU y NIT únicos (restricción UNIQUE + validación previa con 409).
- **RN-07** alerta cuando `stockTotal <= stockMinimo` (incluye productos sin
  existencias registradas, cuyo stock total es 0).
- **RN-09** cada documento se guarda completo o no se guarda: transacción única
  por operación y `with_for_update` sobre las existencias modificadas.
- **RN-10** la fecha siempre la asigna el servidor (Colombia, UTC-5 fijo).
- El último administrador activo no puede desactivarse ni perder el rol.
- Los valores de `rol`, `estado`, `motivo` y `tipo` se validan en la API
  (Pydantic/servicios); en la base se guardan como VARCHAR para mantener el
  DDL simple y portable.
