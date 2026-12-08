# GIM – Gestión de Inventario Móvil (Backend)

API REST en **Python 3.12 + FastAPI + PostgreSQL** para el proyecto académico GIM.
La [app Android](https://github.com/Sebxss1/GimApp#readme) consume esta API
mediante Retrofit y Gson.

- Código por capas: `routers` (HTTP) → `services` (negocio) → `models` (ORM) → PostgreSQL.
- JSON estable en **camelCase**, decimales como **números**, fechas ISO 8601 **sin zona** (hora de Colombia, UTC-5 fijo).
- Sin código asíncrono, sin Alembic.

## Requisitos

- Windows con **Python 3.12.10** (verificar con `python --version`).
- Una base PostgreSQL de desarrollo en Neon y su cadena de conexión.
- PowerShell.

## Instalación

Desde la carpeta del backend, en PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

El archivo de dependencias fija las versiones del entorno de desarrollo e incluye Psycopg para PostgreSQL.

## Variables de entorno

Cree su archivo `.env` a partir de `.env.example` (el `.env` está en `.gitignore`,
nunca se versiona):

```powershell
Copy-Item .env.example .env
```

| Variable | Descripción |
|---|---|
| `DATABASE_URL` | Cadena de PostgreSQL copiada desde **Connect** en Neon, con todos sus parámetros. |
| `JWT_SECRET` | Secreto para firmar los tokens HS256. **Debe cambiarse** por uno propio y largo (32+ caracteres). **La app se niega a arrancar** si falta o si es igual al valor de ejemplo de `.env.example` (error claro en español). |
| `BCRYPT_ROUNDS` | Opcional. Costo de bcrypt (por defecto **12**, el valor normal de producción). Las pruebas usan 4 para correr rápido; no cambia el comportamiento normal. |

Genere su secreto JWT con la biblioteca estándar:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

Copie el resultado en `JWT_SECRET` dentro de su `.env`.

La configuración se lee con `os.getenv` (`app/config.py`). Si existe `.env` en la
raíz, se carga en el entorno con un parser mínimo de la biblioteca estándar
(no se usa python-dotenv, que está prohibido).

## Preparar la base de datos en Neon

Seleccione la base de desarrollo en **Connect** y copie su cadena en `DATABASE_URL`.
El seed crea las tablas automáticamente. El archivo `sql/schema.sql` contiene el
esquema PostgreSQL para una base vacía y se genera desde los modelos con
`python -m app.export_schema`.

## Datos de ejemplo (seed)

```powershell
.\.venv\Scripts\python.exe -m app.seed
```

Crea las tablas y, **si la base está vacía**, inserta:

- Usuarios: `admin@gim.com` / `Admin1234` (**solo para desarrollo**),
  `bodeguero@gim.com` / `Bodega1234`, `consulta@gim.com` / `Consulta1234`.
- 3 categorías, 3 unidades, 2 bodegas, 5 productos y 2 proveedores.
- Una **entrada inicial confirmada** creada con el service real de entradas,
  para que stock, costo promedio y kardex queden coherentes.

El script es idempotente: puede ejecutarse varias veces sin duplicar datos.

## Iniciar el servidor

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 0.0.0.0
```

- Documentación automática (Swagger): <http://localhost:8000/docs>
- Esquema OpenAPI: <http://localhost:8000/openapi.json>

## Pruebas

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Las pruebas usan **SQLite en memoria** (el código real usa PostgreSQL en Neon) y cubren
stock negativo, duplicados, costo promedio, anulaciones, kardex, traslados,
conteos, permisos por rol, bloqueo de login y atomicidad de documentos.

## Nota para la app móvil (Kotlin)

- El **emulador de Android** accede al PC anfitrión por `http://10.0.2.2:8000/`.
- Un **celular físico** en la misma red Wi-Fi usa la IP del PC,
  por ejemplo `http://192.168.1.10:8000/` (verifique con `ipconfig` y que el
  firewall permita el puerto 8000).
- La variante `debug` de Android permite HTTP para el desarrollo local.
  La variante `release` requiere una URL HTTPS.
- Todos los errores llegan como `{"codigo", "mensaje", "detalle"}`; los campos
  van en camelCase y los decimales son números JSON, listos para Gson.

## Estructura

```
app/
  main.py          aplicación FastAPI y manejadores de errores
  config.py        variables de entorno (os.getenv)
  database.py      engine, SessionLocal, Base, get_db
  security.py      bcrypt, JWT, dependencias de sesión y roles
  exceptions.py    AppError y subclases por caso
  tiempo.py        hora de Colombia (UTC-5 fijo)
  models/          tablas SQLAlchemy (español, snake_case)
  schemas/         Pydantic v2 (camelCase, Decimal -> número)
  services/        reglas de negocio por módulo
  routers/         endpoints por módulo (sin negocio)
  seed.py          .\.venv\Scripts\python.exe -m app.seed
  export_schema.py python -m app.export_schema
tests/             pytest (SQLite en memoria)
sql/schema.sql     DDL PostgreSQL generado desde los modelos
docs/              contrato-api.md y modelo-datos.md
```

## Documentación adicional

- [`docs/contrato-api.md`](docs/contrato-api.md): los 49 endpoints con permisos,
  ejemplos de petición/respuesta y códigos de error.
- [`docs/modelo-datos.md`](docs/modelo-datos.md): tablas, columnas, claves,
  relaciones y notas de las reglas de negocio.
