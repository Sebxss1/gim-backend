"""Excepciones de negocio.

Los services las lanzan y main.py las convierte en respuestas JSON con la
forma {"codigo": "...", "mensaje": "...", "detalle": ...}.
"""


class AppError(Exception):
    """Excepción base: cada subclase define su código y su estado HTTP."""

    codigo = "VALIDACION"
    status = 400

    def __init__(self, mensaje: str, detalle=None):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.detalle = detalle


class ValidacionError(AppError):
    codigo = "VALIDACION"
    status = 400


class CredencialesInvalidasError(AppError):
    codigo = "CREDENCIALES_INVALIDAS"
    status = 401


class SesionInvalidaError(AppError):
    codigo = "SESION_INVALIDA"
    status = 401


class SinPermisoError(AppError):
    codigo = "SIN_PERMISO"
    status = 403


class NoEncontradoError(AppError):
    codigo = "NO_ENCONTRADO"
    status = 404


class DuplicadoError(AppError):
    codigo = "DUPLICADO"
    status = 409


class StockInsuficienteError(AppError):
    codigo = "STOCK_INSUFICIENTE"
    status = 409


class EstadoInvalidoError(AppError):
    codigo = "ESTADO_INVALIDO"
    status = 409


class EnUsoError(AppError):
    codigo = "EN_USO"
    status = 409


class UsuarioBloqueadoError(AppError):
    codigo = "USUARIO_BLOQUEADO"
    status = 423
