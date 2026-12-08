# Contrato API – GIM (v1.0.0)

Base URL local: `http://localhost:8000` (emulador Android: `http://10.0.2.2:8000`).
Documentación interactiva: `/docs`. Este contrato describe los **49 endpoints**
implementados; es la referencia para construir el cliente Retrofit + Gson.

## Convenciones generales

- **Autenticación**: todo requiere sesión salvo `POST /auth/login`. El token se
  envía en `Authorization: Bearer <accessToken>`. Expira a los **30 minutos**.
- **JSON en camelCase** (`categoriaId`, `stockMinimo`, `accessToken`, ...).
- **Decimales como NÚMEROS JSON** (no texto): `150.0`, `10.5`.
- **Fechas como texto ISO 8601 sin zona**: `"2026-12-04T10:15:30"` (hora Colombia,
  UTC-5). El servidor asigna siempre las fechas; el cliente nunca las envía.
- **Listados**: devuelven arreglos JSON simples (sin envoltorio) y aceptan
  `limite` (por defecto 100, máximo 500) y `desplazamiento` (por defecto 0).
- **Filtros de fecha** (`desde`, `hasta`): formato `YYYY-MM-DD`, inclusivos.
- **Permisos**: A = administrador, B = bodeguero, C = consulta. "Todos" = A, B y C.
- **No existe ningún DELETE** en toda la API.

### Formato de error (siempre igual)

```json
{ "codigo": "STOCK_INSUFICIENTE", "mensaje": "Stock insuficiente de Martillo (SKU SKU-001): disponible 5, solicitado 8.", "detalle": null }
```

| HTTP | codigo | Cuándo |
|---|---|---|
| 400 | `VALIDACION` | datos inválidos (también errores de Pydantic; `detalle` trae la lista de campos) |
| 401 | `CREDENCIALES_INVALIDAS` | correo o clave incorrectos (mensaje genérico) |
| 401 | `SESION_INVALIDA` | token ausente, inválido o expirado |
| 403 | `SIN_PERMISO` | el rol no puede ejecutar la acción |
| 404 | `NO_ENCONTRADO` | el recurso no existe |
| 409 | `DUPLICADO` | correo, SKU, NIT o nombre repetido |
| 409 | `STOCK_INSUFICIENTE` | la operación dejaría stock negativo o no alcanza para revertir |
| 409 | `ESTADO_INVALIDO` | estado del documento/usuario no permite la operación |
| 409 | `EN_USO` | desactivar algo en uso o cambiar SKU con movimientos |
| 423 | `USUARIO_BLOQUEADO` | cuenta bloqueada (5 intentos fallidos, 10 minutos) |

---

## 1. Auth y usuarios

### POST /auth/login — público
Petición:
```json
{ "correo": "admin@gim.com", "clave": "Admin1234" }
```
Respuesta 200:
```json
{
  "accessToken": "eyJhbGciOi...",
  "tokenType": "Bearer",
  "usuario": { "id": 1, "nombre": "Administrador GIM", "correo": "admin@gim.com", "rol": "administrador" }
}
```
Errores: 400 `VALIDACION`; 401 `CREDENCIALES_INVALIDAS` (no revela si falló el
correo o la clave; usuario inactivo responde igual); 423 `USUARIO_BLOQUEADO`
(tras 5 intentos fallidos, bloqueo de 10 minutos; el contador se reinicia con un
login correcto). El bloqueo queda en auditoría.

### GET /usuarios — A
Query: `limite`, `desplazamiento`. Respuesta 200 (arreglo):
```json
[ { "id": 1, "nombre": "Administrador GIM", "correo": "admin@gim.com", "rol": "administrador", "activo": true, "creadoEn": "2026-12-04T09:00:00" } ]
```
Errores: 401, 403. Nunca se expone `claveHash`.

### POST /usuarios — A
Petición:
```json
{ "nombre": "Laura Pérez", "correo": "laura@gim.com", "clave": "Clave1234", "rol": "bodeguero" }
```
Respuesta 201: `UsuarioSalida` (como arriba). Errores: 400 (clave mínima 8
caracteres, máx. 72 bytes; rol inválido), 401, 403, 409 `DUPLICADO` (correo).
Queda en auditoría (`usuario_creado`).

### PUT /usuarios/{id} — A
Petición (parcial, solo campos enviados):
```json
{ "nombre": "Laura P.", "correo": "laura@gim.com", "rol": "consulta", "activo": false }
```
Respuesta 200: `UsuarioSalida`. Errores: 400, 401, 403, 404, 409 `DUPLICADO`
(correo), 409 `ESTADO_INVALIDO` (no se puede desactivar ni quitar el rol de
administrador al **último administrador activo**). Cambios de rol o estado
quedan en auditoría (`usuario_actualizado`).

### PUT /usuarios/{id}/clave — sesión (cualquier rol, con reglas)
- El **propio usuario** cambia su clave: exige `claveActual` correcta y
  `claveNueva` distinta.
- Un **administrador** restablece la clave de **otro**: no exige `claveActual`
  y desbloquea la cuenta (reinicia intentos).
- Cualquier otro caso: 403.

Petición (propio usuario):
```json
{ "claveActual": "Bodega1234", "claveNueva": "NuevaClave123" }
```
Petición (admin restablece a otro): `{ "claveNueva": "NuevaClave123" }`
Respuesta 200: `{ "mensaje": "Clave actualizada correctamente." }`
Errores: 400 (clave nueva corta o igual a la actual), 401 (clave actual
incorrecta), 403, 404. El restablecimiento queda en auditoría (`clave_restablecida`).

---

## 2. Productos

### GET /productos — todos
Query: `buscar` (SKU o nombre, parcial), `categoriaId`, `activo`, `limite`, `desplazamiento`.
`bajoMinimo=true` limita el listado a productos activos cuyo stock total es menor o igual a su mínimo, igual que en alertas. El stock total suma las existencias de todas las bodegas y vale cero si el producto no tiene existencias.
Respuesta 200 (arreglo):
```json
[ { "id": 1, "sku": "SKU-001", "nombre": "Martillo de acero", "descripcion": null,
    "categoriaId": 1, "unidadId": 1, "costoPromedio": 15.0, "precioVenta": 25.0,
    "stockMinimo": 5.0, "activo": true, "stockTotal": 20.0 } ]
```
Errores: 400 (limite > 500), 401.

### GET /productos/{id} — todos
Respuesta 200 (incluye existencias por bodega y stockTotal):
```json
{ "id": 1, "sku": "SKU-001", "nombre": "Martillo de acero", "descripcion": null,
  "categoriaId": 1, "unidadId": 1, "costoPromedio": 15.0, "precioVenta": 25.0,
  "stockMinimo": 5.0, "activo": true,
  "existencias": [ { "bodegaId": 1, "bodegaNombre": "Bodega Principal", "cantidad": 20.0 } ],
  "stockTotal": 20.0 }
```
Errores: 401, 404.

### POST /productos — A, B
El `costoPromedio` es de solo lectura y se calcula al confirmar entradas.

Petición:
```json
{ "sku": "SKU-006", "nombre": "Llave inglesa", "descripcion": "Acero 10 pulgadas",
  "categoriaId": 1, "unidadId": 1, "precioVenta": 18.5, "stockMinimo": 3 }
```
Respuesta 201: `ProductoSalida` (costoPromedio inicia en 0).
Errores: 400, 401, 403, 404 (categoría/unidad inexistentes), 409 `DUPLICADO` (SKU).

### PUT /productos/{id} — A, B
Petición parcial; mismo formato que POST más `activo`. El SKU **no puede
cambiar** si el producto tiene movimientos (409 `EN_USO`).
Respuesta 200: `ProductoSalida`. Errores: 400, 401, 403, 404, 409 `DUPLICADO`, 409 `EN_USO`.

### GET /productos/{id}/kardex — todos
Query: `bodegaId`, `desde`, `hasta`. Con `bodegaId` el saldo es el de esa bodega;
sin él, el total del producto. `saldoFinal` siempre coincide con la existencia
actual; `saldoInicial = saldoFinal − suma de movimientos del rango`.
Respuesta 200:
```json
{ "productoId": 1, "sku": "SKU-001", "nombre": "Martillo de acero", "bodegaId": null,
  "saldoInicial": 0.0,
  "movimientos": [
    { "id": 1, "productoId": 1, "bodegaId": 1, "tipo": "entrada", "cantidad": 20.0,
      "costoUnitario": 15.0, "saldoBodega": 20.0, "saldoTotal": 20.0,
      "fecha": "2026-12-04T09:30:00", "usuarioId": 1,
      "documentoTipo": "entrada", "documentoId": 1, "observacion": null }
  ],
  "saldoFinal": 20.0 }
```
Errores: 401, 404 (producto o bodega).

---

## 3. Catálogos

### GET /categorias — todos · POST /categorias — A · PUT /categorias/{id} — A
POST/PUT petición: `{ "nombre": "Herramientas" }` (PUT admite también `"activo": false`).
Respuesta 200/201: `{ "id": 1, "nombre": "Herramientas", "activo": true }`
(GET devuelve arreglo). Errores: 400, 401, 403, 404, 409 `DUPLICADO` (nombre).

### GET /unidades — todos · POST /unidades — A · PUT /unidades/{id} — A
POST petición: `{ "nombre": "Kilogramo", "abreviatura": "kg" }`.
Respuesta: `{ "id": 2, "nombre": "Kilogramo", "abreviatura": "kg", "activo": true }`.
PUT admite `nombre`, `abreviatura`, `activo`. **No se puede desactivar** una
unidad usada por productos activos: 409 `EN_USO`. Errores: 400, 401, 403, 404, 409.

### GET /bodegas — todos · POST /bodegas — A · PUT /bodegas/{id} — A
POST petición: `{ "nombre": "Bodega Principal", "ubicacion": "Sede Norte" }`.
Respuesta: `{ "id": 1, "nombre": "Bodega Principal", "ubicacion": "Sede Norte", "activo": true }`.
**No se puede desactivar** una bodega con existencias > 0: 409 `EN_USO`.
Errores: 400, 401, 403, 404, 409.

### GET /bodegas/{id}/existencias — todos
Query: `categoriaId`. Respuesta 200 (arreglo):
```json
[ { "productoId": 1, "sku": "SKU-001", "nombre": "Martillo de acero", "cantidad": 20.0 } ]
```
Errores: 401, 404 (bodega).

---

## 4. Proveedores

### GET /proveedores — todos
Query: `buscar` (nombre o NIT, parcial), `limite`, `desplazamiento`.
Respuesta 200 (arreglo):
```json
[ { "id": 1, "nombre": "Distribuidora Andina", "nit": "900123456-1",
    "contacto": "Laura Gómez", "telefono": "3001234567", "correo": "ventas@andina.com", "activo": true } ]
```

### GET /proveedores/{id} — todos
Respuesta 200 (con productos asociados):
```json
{ "id": 1, "nombre": "Distribuidora Andina", "nit": "900123456-1",
  "contacto": "Laura Gómez", "telefono": "3001234567", "correo": "ventas@andina.com", "activo": true,
  "productos": [ { "productoId": 1, "productoSku": "SKU-001", "productoNombre": "Martillo de acero", "costoReferencia": 14.5 } ] }
```
Errores: 401, 404.

### POST /proveedores — A, B
Petición:
```json
{ "nombre": "Suministros del Valle", "nit": "900987654-2", "contacto": "Carlos Ruiz", "telefono": "3109876543", "correo": "pedidos@valle.com" }
```
Respuesta 201: `ProveedorSalida`. Errores: 400, 401, 403, 409 `DUPLICADO` (NIT).

### PUT /proveedores/{id} — A, B
Parcial: `nombre`, `nit`, `contacto`, `telefono`, `correo`, `activo`.
Errores: 400, 401, 403, 404, 409 `DUPLICADO` (NIT).

### POST /proveedores/{id}/productos — A, B
Crea la asociación o **actualiza** el costo si ya existe.
Petición: `{ "productoId": 1, "costoReferencia": 14.5 }`
Respuesta 201: `{ "productoId": 1, "productoSku": "SKU-001", "productoNombre": "Martillo de acero", "costoReferencia": 14.5 }`
Errores: 400, 401, 403, 404 (proveedor o producto).

### GET /proveedores/{id}/compras — todos
Query: `desde`, `hasta`, `limite`, `desplazamiento`. Devuelve las entradas del
proveedor (arreglo de `EntradaResumen`, ver módulo Entradas). Errores: 401, 404.

---

## 5. Entradas (compras)

### GET /entradas — todos
Query: `desde`, `hasta`, `proveedorId`, `bodegaId`, `estado`, `limite`, `desplazamiento`.
Respuesta 200 (arreglo de resúmenes):
```json
[ { "id": 1, "proveedorId": 1, "bodegaId": 1, "usuarioId": 2, "fecha": "2026-12-04T09:30:00",
    "documento": "FACT-0001", "estado": "confirmada", "total": 300.0,
    "motivoAnulacion": null, "anuladaPor": null, "anuladaEn": null } ]
```

### GET /entradas/{id} — todos
Respuesta 200 (con líneas):
```json
{ "id": 1, "proveedorId": 1, "bodegaId": 1, "usuarioId": 2, "fecha": "2026-12-04T09:30:00",
  "documento": "FACT-0001", "estado": "confirmada", "total": 300.0,
  "motivoAnulacion": null, "anuladaPor": null, "anuladaEn": null,
  "lineas": [ { "id": 1, "productoId": 1, "productoNombre": "Martillo de acero", "cantidad": 20.0, "costoUnitario": 15.0 } ] }
```
Errores: 401, 404.

### POST /entradas — A, B
Petición (`confirmar` por defecto `true`; un borrador no afecta stock):
```json
{ "proveedorId": 1, "bodegaId": 1, "documento": "FACT-0001", "confirmar": true,
  "lineas": [ { "productoId": 1, "cantidad": 20, "costoUnitario": 15.0 },
              { "productoId": 3, "cantidad": 50, "costoUnitario": 4.0 } ] }
```
Respuesta 201: entrada con líneas (como GET/{id}).
Reglas: al menos una línea; cantidad > 0; costo >= 0; producto, proveedor y
bodega **activos**. Al confirmar se aplica el **costo promedio ponderado**
(RN-04) y se generan movimientos `entrada`. Todo el documento es atómico.
Errores: 400, 401, 403, 404, 409 `ESTADO_INVALIDO` (algo inactivo).

### PUT /entradas/{id}/confirmar — A, B
Sin cuerpo. Confirma un borrador (aplica stock, costo promedio y movimientos).
Respuesta 200: entrada confirmada con líneas.
Errores: 401, 403, 404, 409 `ESTADO_INVALIDO` (solo borradores).

### PUT /entradas/{id}/anular — A
Petición: `{ "motivo": "Factura equivocada" }` (mínimo 5 caracteres).
Solo entradas `confirmada`. Revierte el stock con movimientos
`anulacion_entrada` (cantidad negativa). **El costo promedio no se recalcula.**
Si la existencia actual de alguna línea en esa bodega no alcanza para
revertirla: 409 `STOCK_INSUFICIENTE` y no se modifica nada.
Respuesta 200: entrada con `estado: "anulada"`, `motivoAnulacion`, `anuladaPor`, `anuladaEn`.
Errores: 400, 401, 403, 404, 409 `ESTADO_INVALIDO`, 409 `STOCK_INSUFICIENTE`.
Queda en auditoría (`entrada_anulada`).

---

## 6. Salidas (despachos)

### GET /salidas — todos
Query: `desde`, `hasta`, `bodegaId`, `motivo`, `estado`, `limite`, `desplazamiento`.
Respuesta 200 (arreglo):
```json
[ { "id": 1, "bodegaId": 1, "usuarioId": 2, "fecha": "2026-12-04T10:00:00",
    "motivo": "venta", "documento": "DOC-1", "estado": "confirmada", "total": 45.0,
    "motivoAnulacion": null, "anuladaPor": null, "anuladaEn": null } ]
```

### GET /salidas/{id} — todos
Respuesta 200: como el resumen más `lineas`:
```json
"lineas": [ { "id": 1, "productoId": 1, "productoNombre": "Martillo de acero", "cantidad": 3.0, "costoUnitario": 15.0 } ]
```
Errores: 401, 404.

### POST /salidas — A, B
Petición (el costo se toma del **costo promedio vigente**; el cliente no lo envía):
```json
{ "bodegaId": 1, "motivo": "venta", "documento": "DOC-1",
  "lineas": [ { "productoId": 1, "cantidad": 3 }, { "productoId": 3, "cantidad": 2 } ] }
```
`motivo`: `venta` | `consumo` | `merma` | `devolucion_proveedor`.
Reglas: las líneas repetidas del mismo producto **se suman antes de validar**;
si alguna supera la existencia de la bodega se rechaza **todo** el documento
con 409 indicando producto y disponible; no se modifica nada. Las líneas se
guardan agrupadas por producto. Genera movimientos `salida` (cantidad negativa).
Respuesta 201: salida confirmada con líneas y total.
Errores: 400, 401, 403, 404, 409 `ESTADO_INVALIDO` (bodega/producto inactivo),
409 `STOCK_INSUFICIENTE`.

### PUT /salidas/{id}/anular — A
Petición: `{ "motivo": "Despacho equivocado" }` (mínimo 5 caracteres).
Solo salidas `confirmada`. Devuelve el stock con movimientos `anulacion_salida`
(cantidad positiva, al costo guardado en el detalle).
Respuesta 200: salida anulada. Errores: 400, 401, 403, 404, 409 `ESTADO_INVALIDO`.
Queda en auditoría (`salida_anulada`).

---

## 7. Movimientos, traslados, conteos y auditoría

### GET /movimientos — todos
Query: `tipo`, `usuarioId`, `productoId`, `bodegaId`, `desde`, `hasta`, `limite`, `desplazamiento`.
Respuesta 200 (arreglo de movimientos, formato del kardex). Errores: 400, 401.

### POST /traslados — A, B
Petición:
```json
{ "productoId": 1, "bodegaOrigenId": 1, "bodegaDestinoId": 2, "cantidad": 4, "observacion": "Reubicación" }
```
Reglas: origen ≠ destino (400); ambas bodegas activas y producto activo (409);
cantidad <= existencia en origen (409 `STOCK_INSUFICIENTE`). Genera **dos**
movimientos (`traslado_salida` y `traslado_entrada`) con el mismo `documentoId`;
el stock total del producto no cambia.
Respuesta 201:
```json
{ "id": 1, "productoId": 1, "bodegaOrigenId": 1, "bodegaDestinoId": 2,
  "cantidad": 4.0, "usuarioId": 2, "fecha": "2026-12-04T10:30:00", "observacion": "Reubicación" }
```
Errores: 400, 401, 403, 404, 409. Queda en auditoría (`traslado_creado`).

### GET /traslados — todos
Query: `limite`, `desplazamiento`. Arreglo del formato anterior. Errores: 401.

### GET /conteos — todos
Query: `limite`, `desplazamiento`. Respuesta 200 (arreglo):
```json
[ { "id": 1, "bodegaId": 1, "usuarioId": 2, "fecha": "2026-12-04T11:00:00",
    "estado": "pendiente", "aprobadoPor": null, "aprobadoEn": null, "motivoAjuste": null } ]
```

### GET /conteos/{id} — todos
Respuesta 200 (con líneas; el servidor llenó sistema y diferencia):
```json
{ "id": 1, "bodegaId": 1, "usuarioId": 2, "fecha": "2026-12-04T11:00:00",
  "estado": "pendiente", "aprobadoPor": null, "aprobadoEn": null, "motivoAjuste": null,
  "lineas": [ { "id": 1, "productoId": 1, "productoNombre": "Martillo de acero",
                "cantidadSistema": 20.0, "cantidadContada": 18.0, "diferencia": -2.0 } ] }
```
Errores: 401, 404.

### POST /conteos — A, B
Petición:
```json
{ "bodegaId": 1, "lineas": [ { "productoId": 1, "cantidadContada": 18 },
                             { "productoId": 3, "cantidadContada": 47 } ] }
```
Crea el conteo en estado `pendiente`; **no modifica existencias**.
Errores: 400, 401, 403, 404, 409 `ESTADO_INVALIDO` (bodega inactiva).

### PUT /conteos/{id}/aprobar — A
Petición: `{ "motivo": "Ajuste por conteo físico" }` (mínimo 5 caracteres).
Solo conteos `pendiente`. Para cada línea el ajuste es
`cantidadContada − existencia ACTUAL` (no la foto antigua); si es distinto de
cero genera un movimiento `ajuste`. Al final la existencia queda igual al conteo.
Respuesta 200: conteo `aprobado` con `aprobadoPor`, `aprobadoEn`, `motivoAjuste`.
Errores: 400, 401, 403, 404, 409 `ESTADO_INVALIDO`. Auditoría: `conteo_aprobado`.

### PUT /conteos/{id}/anular — A
Petición: `{ "motivo": "Conteo registrado por error" }` (5 a 255 caracteres).
Revierte los ajustes realmente aplicados al aprobar el conteo, sobre el stock
actual. Registra movimientos `anulacion_ajuste`, conserva el motivo de aprobación
y registra el motivo de anulación en el kardex y en auditoría (`conteo_anulado`).
Respuesta 200: conteo `anulado`. Errores: 400, 401, 403, 404, 409 si el conteo
no está aprobado o alguna reversión dejaría el stock negativo.

### GET /auditoria — solo A
Query: `desde`, `hasta`, `usuarioId`, `accion`, `limite`, `desplazamiento`.
Respuesta 200 (arreglo):
```json
[ { "id": 1, "usuarioId": 1, "accion": "entrada_anulada",
    "detalle": "Entrada 1 anulada: Factura equivocada", "fecha": "2026-12-04T12:00:00" } ]
```
Errores: 401, 403.

---

## 8. Reportes

### GET /panel — todos
Respuesta 200:
```json
{ "productosActivos": 5, "valorInventario": 1490.0, "productosBajoMinimo": 1,
  "movimientosHoy": 7,
  "ultimosMovimientos": [ { "id": 7, "productoId": 1, "bodegaId": 1, "tipo": "salida",
    "cantidad": -3.0, "costoUnitario": 15.0, "saldoBodega": 17.0, "saldoTotal": 17.0,
    "fecha": "2026-12-04T10:00:00", "usuarioId": 2, "documentoTipo": "salida",
    "documentoId": 1, "observacion": null } ] }
```
`valorInventario` = suma de cantidad × costo promedio. `ultimosMovimientos`: los 5 más recientes.

### GET /alertas — todos
Query: `limite`, `desplazamiento`. Productos activos con `stockTotal <= stockMinimo` (RN-07).
Respuesta 200 (arreglo):
```json
[ { "productoId": 3, "sku": "SKU-003", "nombre": "Guantes de seguridad", "stockTotal": 8.0, "stockMinimo": 10.0 } ]
```

### GET /reportes/existencias — todos
Query: `agruparPor` = `bodega` (defecto) | `categoria`. Valor = cantidad × costo promedio.
Respuesta 200:
```json
{ "agruparPor": "bodega",
  "grupos": [ { "id": 1, "nombre": "Bodega Principal", "valor": 1490.0,
    "productos": [ { "productoId": 1, "sku": "SKU-001", "nombre": "Martillo de acero",
                     "cantidad": 20.0, "costoPromedio": 15.0, "valor": 300.0 } ] } ],
  "totalGeneral": 1490.0 }
```
Errores: 400 (agruparPor inválido), 401.

### GET /reportes/movimientos — todos
Query: `desde`, `hasta` (opcionales; sin ellos, todo el histórico).
Totales del período; `traslados` cuenta solo `traslado_salida` para no duplicar.
Respuesta 200:
```json
{ "desde": "2026-12-01", "hasta": "2026-12-04",
  "entradas":  { "movimientos": 5, "cantidadTotal": 195.0, "valorTotal": 1490.0 },
  "salidas":   { "movimientos": 2, "cantidadTotal": 5.0,   "valorTotal": 83.0 },
  "traslados": { "movimientos": 1, "cantidadTotal": 4.0,   "valorTotal": 60.0 },
  "ajustes":   { "movimientos": 1, "cantidadTotal": 2.0,   "valorTotal": 8.0 } }
```

### GET /reportes/rotacion — todos
Query: `desde`, `hasta`, `limite` (por defecto 10). "Cantidad despachada" =
movimientos `salida` del período (en valor absoluto). Rankea productos activos;
la lista de menor rotación incluye productos con despacho 0.
Respuesta 200:
```json
{ "desde": null, "hasta": null,
  "mayorRotacion": [ { "productoId": 1, "sku": "SKU-001", "nombre": "Martillo de acero", "cantidadDespachada": 6.0 } ],
  "menorRotacion": [ { "productoId": 5, "sku": "SKU-005", "nombre": "Pintura blanca", "cantidadDespachada": 0.0 } ] }
```

---

## Resumen de endpoints (49)

| # | Método | Ruta | Permiso |
|---|---|---|---|
| 1 | POST | /auth/login | público |
| 2 | GET | /usuarios | A |
| 3 | POST | /usuarios | A |
| 4 | PUT | /usuarios/{id} | A |
| 5 | PUT | /usuarios/{id}/clave | sesión (reglas) |
| 6 | GET | /productos | todos |
| 7 | GET | /productos/{id} | todos |
| 8 | POST | /productos | A, B |
| 9 | PUT | /productos/{id} | A, B |
| 10 | GET | /productos/{id}/kardex | todos |
| 11 | GET | /categorias | todos |
| 12 | POST | /categorias | A |
| 13 | PUT | /categorias/{id} | A |
| 14 | GET | /unidades | todos |
| 15 | POST | /unidades | A |
| 16 | PUT | /unidades/{id} | A |
| 17 | GET | /bodegas | todos |
| 18 | POST | /bodegas | A |
| 19 | PUT | /bodegas/{id} | A |
| 20 | GET | /bodegas/{id}/existencias | todos |
| 21 | GET | /proveedores | todos |
| 22 | GET | /proveedores/{id} | todos |
| 23 | POST | /proveedores | A, B |
| 24 | PUT | /proveedores/{id} | A, B |
| 25 | POST | /proveedores/{id}/productos | A, B |
| 26 | GET | /proveedores/{id}/compras | todos |
| 27 | GET | /entradas | todos |
| 28 | GET | /entradas/{id} | todos |
| 29 | POST | /entradas | A, B |
| 30 | PUT | /entradas/{id}/confirmar | A, B |
| 31 | PUT | /entradas/{id}/anular | A |
| 32 | GET | /salidas | todos |
| 33 | GET | /salidas/{id} | todos |
| 34 | POST | /salidas | A, B |
| 35 | PUT | /salidas/{id}/anular | A |
| 36 | GET | /movimientos | todos |
| 37 | POST | /traslados | A, B |
| 38 | GET | /traslados | todos |
| 39 | GET | /conteos | todos |
| 40 | GET | /conteos/{id} | todos |
| 41 | POST | /conteos | A, B |
| 42 | PUT | /conteos/{id}/aprobar | A |
| 43 | GET | /auditoria | A |
| 44 | GET | /panel | todos |
| 45 | GET | /alertas | todos |
| 46 | GET | /reportes/existencias | todos |
| 47 | GET | /reportes/movimientos | todos |
| 48 | GET | /reportes/rotacion | todos |
| 49 | PUT | /conteos/{id}/anular | A |
