"""Base común de los schemas: camelCase y decimales como número JSON."""
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer
from pydantic.alias_generators import to_camel

# Pydantic v2 serializa Decimal como texto por defecto; aquí se fuerza a
# float para que Gson (Kotlin) reciba NÚMEROS JSON, no cadenas.
Numero = Annotated[Decimal, PlainSerializer(float, return_type=float)]


class CamelModel(BaseModel):
    """Modelo base: alias camelCase, acepta también snake_case, lee ORM."""

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )


class MotivoRequest(CamelModel):
    """Motivo obligatorio para anular documentos o aprobar conteos (RN-02)."""

    motivo: str = Field(min_length=5, max_length=255)


class MensajeSalida(CamelModel):
    mensaje: str
