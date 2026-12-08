"""Usuarios: login con bloqueo, CRUD, cambio y restablecimiento de clave."""
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import config
from app.exceptions import (
    CredencialesInvalidasError,
    DuplicadoError,
    EstadoInvalidoError,
    NoEncontradoError,
    SinPermisoError,
    UsuarioBloqueadoError,
    ValidacionError,
)
from app.models.usuario import Usuario
from app.schemas.usuarios import ClaveCambio, UsuarioActualizar, UsuarioCrear
from app.security import crear_token, hash_clave, verificar_clave
from app.services import auditoria
from app.tiempo import ahora

MENSAJE_LOGIN = "Correo o clave incorrectos."


def obtener(db: Session, usuario_id: int) -> Usuario:
    usuario = db.get(Usuario, usuario_id)
    if usuario is None:
        raise NoEncontradoError("Usuario no encontrado.")
    return usuario


def autenticar(db: Session, correo: str, clave: str) -> tuple[Usuario, str]:
    """Login: no revela si falló el correo o la clave; bloquea tras 5 fallos."""
    usuario = db.scalar(select(Usuario).where(Usuario.correo == correo))
    if usuario is None:
        raise CredencialesInvalidasError(MENSAJE_LOGIN)
    if usuario.bloqueado_hasta is not None and usuario.bloqueado_hasta > ahora():
        auditoria.registrar(
            db, usuario.id, "login_bloqueado",
            f"Intento de inicio de sesión con cuenta bloqueada: {usuario.correo}.",
        )
        db.commit()
        raise UsuarioBloqueadoError(
            "Cuenta bloqueada temporalmente. Intente de nuevo más tarde."
        )
    if not usuario.activo:
        # Mismo mensaje genérico: no se revela el motivo (decisión documentada).
        raise CredencialesInvalidasError(MENSAJE_LOGIN)
    if not verificar_clave(clave, usuario.clave_hash):
        usuario.intentos_fallidos += 1
        if usuario.intentos_fallidos >= config.INTENTOS_MAX_LOGIN:
            usuario.bloqueado_hasta = ahora() + timedelta(minutes=config.MINUTOS_BLOQUEO)
            auditoria.registrar(
                db, usuario.id, "login_bloqueado",
                f"Bloqueo por {config.INTENTOS_MAX_LOGIN} intentos fallidos: {usuario.correo}.",
            )
            db.commit()
            raise UsuarioBloqueadoError(
                f"Cuenta bloqueada por {config.MINUTOS_BLOQUEO} minutos "
                f"tras {config.INTENTOS_MAX_LOGIN} intentos fallidos."
            )
        db.commit()
        raise CredencialesInvalidasError(MENSAJE_LOGIN)
    usuario.intentos_fallidos = 0
    usuario.bloqueado_hasta = None
    db.commit()
    return usuario, crear_token(usuario)


def listar(db: Session, limite: int, desplazamiento: int) -> list[Usuario]:
    consulta = select(Usuario).order_by(Usuario.id)
    return list(db.scalars(consulta.limit(limite).offset(desplazamiento)).all())


def crear(db: Session, datos: UsuarioCrear, actual: Usuario) -> Usuario:
    if db.scalar(select(Usuario).where(Usuario.correo == datos.correo)) is not None:
        raise DuplicadoError("Ya existe un usuario con ese correo.")
    usuario = Usuario(
        nombre=datos.nombre,
        correo=datos.correo,
        clave_hash=hash_clave(datos.clave),
        rol=datos.rol,
    )
    db.add(usuario)
    db.flush()
    auditoria.registrar(
        db, actual.id, "usuario_creado",
        f"Usuario {usuario.correo} creado con rol {usuario.rol}.",
    )
    db.commit()
    db.refresh(usuario)
    return usuario


def _admins_activos(db: Session, excluir_id: int) -> int:
    return db.scalar(
        select(func.count(Usuario.id)).where(
            Usuario.rol == "administrador",
            Usuario.activo.is_(True),
            Usuario.id != excluir_id,
        )
    )


def actualizar(
    db: Session, usuario_id: int, datos: UsuarioActualizar, actual: Usuario
) -> Usuario:
    usuario = obtener(db, usuario_id)
    cambios = datos.model_dump(exclude_unset=True)
    if "correo" in cambios and cambios["correo"] != usuario.correo:
        if db.scalar(select(Usuario).where(Usuario.correo == cambios["correo"])) is not None:
            raise DuplicadoError("Ya existe un usuario con ese correo.")
    nuevo_rol = cambios.get("rol", usuario.rol)
    nuevo_activo = cambios.get("activo", usuario.activo)
    pierde_admin = usuario.rol == "administrador" and usuario.activo and (
        nuevo_rol != "administrador" or not nuevo_activo
    )
    if pierde_admin and _admins_activos(db, excluir_id=usuario.id) == 0:
        raise EstadoInvalidoError(
            "No se puede desactivar ni cambiar el rol del último administrador activo."
        )
    for campo, valor in cambios.items():
        setattr(usuario, campo, valor)
    if "rol" in cambios or "activo" in cambios:
        auditoria.registrar(
            db, actual.id, "usuario_actualizado",
            f"Usuario {usuario.correo}: rol={usuario.rol}, activo={usuario.activo}.",
        )
    db.commit()
    db.refresh(usuario)
    return usuario


def cambiar_clave(
    db: Session, usuario_id: int, datos: ClaveCambio, actual: Usuario
) -> Usuario:
    """Clave propia (exige clave actual) o restablecimiento por administrador."""
    usuario = obtener(db, usuario_id)
    if actual.id == usuario.id:
        if not datos.clave_actual or not verificar_clave(datos.clave_actual, usuario.clave_hash):
            raise CredencialesInvalidasError("La clave actual no es correcta.")
        if datos.clave_actual == datos.clave_nueva:
            raise ValidacionError("La clave nueva debe ser distinta de la actual.")
    elif actual.rol == "administrador":
        # Restablecimiento: desbloquea la cuenta y reinicia el contador.
        usuario.intentos_fallidos = 0
        usuario.bloqueado_hasta = None
        auditoria.registrar(
            db, actual.id, "clave_restablecida",
            f"Clave restablecida para {usuario.correo}.",
        )
    else:
        raise SinPermisoError(
            "Solo el propio usuario o un administrador pueden cambiar la clave."
        )
    usuario.clave_hash = hash_clave(datos.clave_nueva)
    db.commit()
    db.refresh(usuario)
    return usuario
