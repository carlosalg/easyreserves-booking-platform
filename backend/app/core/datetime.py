from datetime import datetime, timezone


def as_utc(value: datetime) -> datetime:
    """Devuelve una fecha consciente de zona horaria.

    En este prototipo, una fecha sin zona se interpreta como UTC porque así se
    comportaba la versión anterior. Es una convención provisional: antes de
    producción hay que definir la zona del evento y guardarla explícitamente.
    """

    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)
