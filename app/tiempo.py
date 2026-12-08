"""Hora del servidor: Colombia, desplazamiento fijo UTC-5 (sin zoneinfo).

Las fechas se guardan y se devuelven como datetime naive (sin zona), por eso
el JSON sale como texto ISO 8601 sin zona, por ejemplo 2026-12-04T10:15:30.
"""
from datetime import date, datetime, time, timedelta, timezone

COLOMBIA = timezone(timedelta(hours=-5), name="UTC-5")


def ahora() -> datetime:
    """Fecha y hora actual de Colombia, sin zona y sin microsegundos."""
    return datetime.now(COLOMBIA).replace(tzinfo=None, microsecond=0)


def limites_fecha(
    desde: date | None, hasta: date | None
) -> tuple[datetime | None, datetime | None]:
    """Convierte fechas (YYYY-MM-DD) en límites de día completo inclusivos."""
    inicio = datetime.combine(desde, time.min) if desde is not None else None
    fin = datetime.combine(hasta, time.max) if hasta is not None else None
    return inicio, fin
