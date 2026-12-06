from datetime import datetime, timezone


def as_utc(value: datetime | str) -> datetime:
    """Devuelve una fecha consciente de zona horaria.

    Acepta una cadena ISO porque SQLite y DynamoDB devuelven las fechas
    serializadas. En este prototipo, una fecha sin zona se interpreta como UTC
    porque así se comportaba la versión anterior.
    """

    parsed = datetime.fromisoformat(value) if isinstance(value, str) else value
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)
