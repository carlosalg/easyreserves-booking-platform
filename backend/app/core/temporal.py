from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from fastapi import HTTPException

from app.core.datetime import utc_now


def _invalid_timezone(name: str) -> HTTPException:
    return HTTPException(
        status_code=422,
        detail=f"Zona horaria IANA inválida: {name!r}.",
    )


def resolve_timezone(name: str | None) -> tuple[str | None, ZoneInfo | None]:
    if name is None or not name.strip():
        return None, None
    normalized = name.strip()
    try:
        return normalized, ZoneInfo(normalized)
    except Exception as error:
        raise _invalid_timezone(normalized) from error


def _to_utc(value: datetime, zone: ZoneInfo | None, field: str) -> datetime:
    if value.tzinfo is not None:
        return value.astimezone(timezone.utc)
    if zone is None:
        # Compatibilidad con eventos antiguos: una fecha sin zona se
        # interpreta como UTC cuando no trae zona.
        return value.replace(tzinfo=timezone.utc)

    first = value.replace(tzinfo=zone, fold=0)
    second = value.replace(tzinfo=zone, fold=1)
    round_trip = first.astimezone(timezone.utc).astimezone(zone)
    if round_trip.replace(tzinfo=None) != value:
        raise HTTPException(
            status_code=422,
            detail=(
                f"La hora de {field} no existe en la zona {zone.key} "
                "por el cambio de horario estacional."
            ),
        )
    if first.utcoffset() != second.utcoffset():
        raise HTTPException(
            status_code=422,
            detail=(
                f"La hora de {field} es ambigua en la zona {zone.key} "
                "por el cambio de horario estacional. Elige otra hora."
            ),
        )
    return first.astimezone(timezone.utc)


def normalize_event_times(
    starts_at: datetime | None,
    ends_at: datetime | None,
    timezone_name: str | None,
    *,
    legacy_date: datetime | None = None,
) -> tuple[datetime, datetime | None, str | None]:
    """Normaliza el inicio/fin del evento.

    Un evento nuevo debe enviar `starts_at`, `ends_at` y `timezone`. El campo
    `date` se conserva como alias de inicio para clientes anteriores.
    """

    new_style = (
        starts_at is not None
        or ends_at is not None
        or (timezone_name is not None and bool(timezone_name.strip()))
    )
    start_input = starts_at or legacy_date
    if start_input is None:
        raise HTTPException(
            status_code=422,
            detail="El evento debe incluir starts_at o date.",
        )
    if new_style:
        if not timezone_name or not timezone_name.strip():
            raise HTTPException(
                status_code=422,
                detail="Los eventos nuevos requieren timezone IANA.",
            )
        if ends_at is None:
            raise HTTPException(
                status_code=422,
                detail="Los eventos nuevos requieren ends_at.",
            )

    normalized_timezone, zone = resolve_timezone(timezone_name)
    start_utc = _to_utc(start_input, zone, "inicio")
    end_utc = (
        _to_utc(ends_at, zone, "finalización")
        if ends_at is not None
        else None
    )
    if end_utc is not None and end_utc <= start_utc:
        raise HTTPException(
            status_code=422,
            detail="ends_at debe ser posterior a starts_at.",
        )
    if start_utc <= utc_now():
        raise HTTPException(
            status_code=422,
            detail="La fecha y hora del evento deben ser futuras.",
        )
    return start_utc, end_utc, normalized_timezone
