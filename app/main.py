"""Aplicación FastAPI: registro de routers y manejadores de errores.

Todos los errores salen con la forma {"codigo", "mensaje", "detalle"} para
que la app móvil (Retrofit + Gson) los pueda leer de manera estable.
"""
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import config
from app.exceptions import AppError
from app.routers import (
    auth,
    catalogos,
    entradas,
    movimientos,
    productos,
    proveedores,
    reportes,
    salidas,
)

_COMANDO_SECRETO = 'python -c "import secrets; print(secrets.token_hex(32))"'


def _secreto_ejemplo() -> str:
    """Valor de JWT_SECRET publicado en .env.example (nunca debe usarse)."""
    archivo = Path(__file__).resolve().parent.parent / ".env.example"
    if archivo.exists():
        for linea in archivo.read_text(encoding="utf-8").splitlines():
            limpia = linea.strip()
            if limpia.startswith("JWT_SECRET="):
                return limpia.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def _validar_secreto() -> None:
    """La app se niega a arrancar sin un secreto JWT propio y válido."""
    if not config.JWT_SECRET:
        raise RuntimeError(
            "Falta la variable de entorno JWT_SECRET. Cree su archivo .env a partir "
            f"de .env.example y genere un secreto propio con: {_COMANDO_SECRETO}"
        )
    if config.JWT_SECRET == _secreto_ejemplo():
        raise RuntimeError(
            "JWT_SECRET no puede ser el valor de ejemplo de .env.example. "
            f"Genere uno propio con: {_COMANDO_SECRETO}"
        )


_validar_secreto()

app = FastAPI(
    title="GIM – Gestión de Inventario Móvil",
    version="1.0.0",
    description="API REST del proyecto académico GIM (backend Python + PostgreSQL).",
)

app.include_router(auth.router)
app.include_router(productos.router)
app.include_router(catalogos.router)
app.include_router(proveedores.router)
app.include_router(entradas.router)
app.include_router(salidas.router)
app.include_router(movimientos.router)
app.include_router(reportes.router)


def _respuesta_error(status: int, codigo: str, mensaje: str, detalle=None) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content={"codigo": codigo, "mensaje": mensaje, "detalle": detalle},
    )


@app.exception_handler(AppError)
def manejar_app_error(request: Request, exc: AppError) -> JSONResponse:
    return _respuesta_error(exc.status, exc.codigo, exc.mensaje, exc.detalle)


@app.exception_handler(RequestValidationError)
def manejar_validacion(request: Request, exc: RequestValidationError) -> JSONResponse:
    detalle = [
        {"campo": ".".join(str(parte) for parte in e["loc"]), "mensaje": e["msg"]}
        for e in exc.errors()
    ]
    return _respuesta_error(400, "VALIDACION", "Datos de entrada inválidos.", detalle)


_MENSAJES_HTTP = {
    400: "Solicitud inválida.",
    401: "Sesión inválida.",
    403: "No tiene permiso para esta acción.",
    404: "Recurso no encontrado.",
    405: "Método no permitido.",
}
_CODIGOS_HTTP = {
    401: "SESION_INVALIDA",
    403: "SIN_PERMISO",
    404: "NO_ENCONTRADO",
}


@app.exception_handler(StarletteHTTPException)
def manejar_http(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    codigo = _CODIGOS_HTTP.get(exc.status_code, "VALIDACION")
    mensaje = _MENSAJES_HTTP.get(exc.status_code, str(exc.detail))
    return _respuesta_error(exc.status_code, codigo, mensaje)


@app.exception_handler(IntegrityError)
def manejar_integridad(request: Request, exc: IntegrityError) -> JSONResponse:
    # Red de seguridad ante carreras en restricciones únicas o CHECK.
    return _respuesta_error(
        409, "DUPLICADO",
        "La operación viola una restricción de la base de datos (duplicado o valor inválido).",
    )
