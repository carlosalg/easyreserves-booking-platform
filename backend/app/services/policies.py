from datetime import datetime, timedelta
from typing import Any

from app.core.config import settings
from app.core.datetime import as_utc, utc_now


def event_start(event: dict[str, Any]) -> datetime:
    return as_utc(event.get("starts_at") or event["date"])


def event_end(event: dict[str, Any]) -> datetime | None:
    value = event.get("ends_at")
    return as_utc(value) if value else None


def cancellation_deadline(event: dict[str, Any]) -> datetime:
    return event_start(event) - timedelta(
        hours=settings.cancellation_cutoff_hours
    )


def attendance_opens_at(event: dict[str, Any]) -> datetime:
    return event_start(event) - timedelta(
        minutes=settings.attendance_open_minutes_before
    )


def attendance_closes_at(event: dict[str, Any]) -> datetime | None:
    # La asistencia se cierra con la finalización real. Los eventos antiguos
    # sin ends_at no tienen un cierre conocido; no se inventa una duración.
    return event_end(event)


def event_is_started(
    event: dict[str, Any],
    now: datetime | None = None,
) -> bool:
    return event_start(event) <= (now or utc_now())


def event_is_finished(
    event: dict[str, Any],
    now: datetime | None = None,
) -> bool:
    end = event_end(event)
    return end is not None and end <= (now or utc_now())


def can_book(
    event: dict[str, Any],
    now: datetime | None = None,
) -> tuple[bool, str]:
    if event.get("status") != "PUBLISHED":
        return False, "El evento no está publicado."
    if event_is_started(event, now):
        return False, "El evento ya comenzó; no se aceptan nuevas reservas."
    return True, ""


def can_cancel(
    event: dict[str, Any],
    booking: dict[str, Any],
    now: datetime | None = None,
    *,
    administrative: bool = False,
) -> tuple[bool, str]:
    current = now or utc_now()
    if booking.get("status") == "CANCELLED":
        return False, "La reserva ya está cancelada."
    if booking.get("status") == "COMPLETED":
        return False, "La asistencia ya fue confirmada; no se puede cancelar."
    if booking.get("status") != "CONFIRMED":
        return False, "La reserva no está activa."
    if administrative:
        return True, ""
    if event_is_started(event, current):
        return False, "El evento ya comenzó; no se puede cancelar."
    if current > cancellation_deadline(event):
        return False, (
            "El plazo de cancelación terminó. "
            "Contacta a la empresa organizadora."
        )
    return True, ""


def can_attend(
    event: dict[str, Any],
    booking: dict[str, Any],
    now: datetime | None = None,
) -> tuple[bool, str]:
    current = now or utc_now()
    if booking.get("status") == "CANCELLED":
        return False, "La reserva está cancelada."
    if booking.get("status") == "COMPLETED":
        return False, "La asistencia ya fue confirmada."
    if booking.get("status") != "CONFIRMED":
        return False, "La reserva no está confirmada."
    if current < attendance_opens_at(event):
        return False, (
            "La asistencia se habilita "
            f"{settings.attendance_open_minutes_before} minutos antes del evento."
        )
    end = attendance_closes_at(event)
    if end is not None and current > end:
        return False, "La ventana para confirmar asistencia terminó."
    return True, ""


def event_policy_view(
    event: dict[str, Any],
    now: datetime | None = None,
) -> dict[str, Any]:
    closes_at = attendance_closes_at(event)
    return {
        "is_started": event_is_started(event, now),
        "is_finished": event_is_finished(event, now),
        "cancellation_deadline": cancellation_deadline(event).isoformat(),
        "attendance_opens_at": attendance_opens_at(event).isoformat(),
        "attendance_closes_at": closes_at.isoformat() if closes_at else None,
    }


def booking_policy_view(
    booking: dict[str, Any],
    event: dict[str, Any] | None,
    *,
    allow_cancel: bool,
    allow_attendance: bool,
    now: datetime | None = None,
) -> dict[str, Any]:
    if not event:
        return {
            "can_cancel": False,
            "cancel_blocked_reason": "Evento no disponible",
            "can_attend": False,
            "attendance_blocked_reason": "Evento no disponible",
        }
    cancel_allowed, cancel_reason = can_cancel(event, booking, now)
    attend_allowed, attend_reason = can_attend(event, booking, now)
    return {
        "can_cancel": allow_cancel and cancel_allowed,
        "cancel_blocked_reason": None
        if allow_cancel and cancel_allowed
        else cancel_reason,
        "can_attend": allow_attendance and attend_allowed,
        "attendance_blocked_reason": None
        if allow_attendance and attend_allowed
        else attend_reason,
    }
