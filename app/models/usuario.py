"""Tabla usuarios."""
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String, text, true
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.tiempo import ahora

class Usuario(Base):
    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nombre: Mapped[str] = mapped_column(String(120), nullable=False)
    correo: Mapped[str] = mapped_column(String(160), nullable=False, unique=True)
    clave_hash: Mapped[str] = mapped_column(String(120), nullable=False)
    # Valores permitidos: administrador | bodeguero | consulta (valida la API)
    rol: Mapped[str] = mapped_column(String(20), nullable=False)
    activo: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )
    intentos_fallidos: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    bloqueado_hasta: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=ahora)
