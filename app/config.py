"""Configuración del proyecto.

Toda la configuración se lee con os.getenv. Si existe un archivo .env en la
raíz del proyecto, se carga primero en os.environ con un parser mínimo de la
biblioteca estándar (python-dotenv está prohibido en este proyecto).
"""
import os
from pathlib import Path

_RAIZ = Path(__file__).resolve().parent.parent


def _cargar_env() -> None:
    """Carga el archivo .env (si existe) sin pisar variables ya definidas."""
    archivo = _RAIZ / ".env"
    if not archivo.exists():
        return
    for linea in archivo.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        clave, valor = linea.split("=", 1)
        valor = valor.strip().strip('"').strip("'")
        os.environ.setdefault(clave.strip(), valor)


_cargar_env()

# Conexión PostgreSQL
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()

# Seguridad (JWT_SECRET no tiene valor por defecto: debe definirse siempre)
JWT_SECRET = os.getenv("JWT_SECRET", "")
JWT_MINUTOS_EXPIRACION = 30

# Costo de bcrypt: 12 por defecto (producción); las pruebas usan 4 para
# acelerar. No cambia el comportamiento normal ni la verificación de hashes.
BCRYPT_ROUNDS = int(os.getenv("BCRYPT_ROUNDS", "12"))

# Reglas de bloqueo de inicio de sesión
INTENTOS_MAX_LOGIN = 5
MINUTOS_BLOQUEO = 10
