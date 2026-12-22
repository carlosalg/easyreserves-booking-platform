from datetime import datetime
from uuid import NAMESPACE_URL, uuid5

from app.core.config import settings
from app.core.datetime import utc_now
from app.models.notifications import (
    NOTIFICATION_FAILED,
    NOTIFICATION_PENDING,
)
from app.services import policies


def _notification_id(deduplication_key: str) -> str:
    return str(uuid5(NAMESPACE_URL, f"easyreserves:notification:{deduplication_key}"))


def _email(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    normalized = value.strip()
    return normalized or None


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _booking_payload(booking: dict, event: dict) -> dict:
    return {
        "booking_id": booking.get("id"),
        "ticket_code": booking.get("ticket_code"),
        "event_title": event.get("title"),
        "event_starts_at": _iso(policies.event_start(event)),
        "event_ends_at": _iso(policies.event_end(event)),
        "event_timezone": event.get("timezone"),
        "event_city": event.get("city"),
        "quantity": booking.get("quantity"),
        "total": booking.get("total"),
        "currency": event.get("currency", "COP"),
    }


def _enqueue(
    tx,
    *,
    type: str,
    reference_type: str,
    reference_id: str,
    owner_id: str,
    recipient_email: str | None,
    payload: dict,
    deduplication_key: str,
) -> dict:
    now = utc_now().isoformat()
    recipient = _email(recipient_email)
    status = NOTIFICATION_PENDING if recipient else NOTIFICATION_FAILED
    record = {
        "id": _notification_id(deduplication_key),
        "version": 1,
        "reference_type": reference_type,
        "reference_id": reference_id,
        "owner_id": owner_id,
        "type": type,
        "channel": "EMAIL",
        "recipient_email": recipient,
        "payload": payload,
        "status": status,
        "attempts": 0,
        "max_attempts": settings.notification_max_attempts,
        "next_attempt_at": now,
        "lease_expires_at": None,
        "created_at": now,
        "updated_at": now,
        "sent_at": None,
        "last_error": None if recipient else "Destinatario sin correo",
        "deduplication_key": deduplication_key,
        "provider_message_id": None,
    }
    return tx.put_notification(record)


def booking_confirmed(tx, booking: dict, customer: dict, event: dict) -> dict:
    payload = _booking_payload(booking, event)
    payload.update(
        subject=f"Reserva confirmada: {event.get('title') or 'EasyReserves'}",
        body=(
            f"Tu reserva {booking.get('ticket_code')} para "
            f"{event.get('title') or 'el evento'} está confirmada."
        ),
    )
    return _enqueue(
        tx,
        type="booking.confirmed",
        reference_type="BOOKING",
        reference_id=booking["id"],
        owner_id=booking["customer_id"],
        recipient_email=customer.get("email"),
        payload=payload,
        deduplication_key=f"booking.confirmed:{booking['id']}",
    )


def booking_cancelled(
    tx,
    booking: dict,
    customer: dict,
    event: dict,
    *,
    reason: str | None,
    administrative: bool,
) -> dict:
    payload = _booking_payload(booking, event)
    payload.update(
        subject=f"Reserva cancelada: {event.get('title') or 'EasyReserves'}",
        body=(
            f"La reserva {booking.get('ticket_code')} fue cancelada. "
            "El cupo vuelve a estar disponible."
        ),
        reason=reason,
        administrative=administrative,
    )
    return _enqueue(
        tx,
        type="booking.cancelled",
        reference_type="BOOKING",
        reference_id=booking["id"],
        owner_id=booking["customer_id"],
        recipient_email=customer.get("email"),
        payload=payload,
        deduplication_key=f"booking.cancelled:{booking['id']}",
    )


def attendance_confirmed(
    tx,
    booking: dict,
    customer: dict,
    event: dict,
    *,
    attended_at: str,
) -> dict:
    payload = _booking_payload(booking, event)
    payload.update(
        subject=f"Asistencia confirmada: {event.get('title') or 'EasyReserves'}",
        body=(
            f"La asistencia de la reserva {booking.get('ticket_code')} "
            "fue confirmada."
        ),
        attended_at=attended_at,
    )
    return _enqueue(
        tx,
        type="booking.attendance_confirmed",
        reference_type="BOOKING",
        reference_id=booking["id"],
        owner_id=booking["customer_id"],
        recipient_email=customer.get("email"),
        payload=payload,
        deduplication_key=f"booking.attendance_confirmed:{booking['id']}",
    )


def event_published(tx, event: dict, owner: dict) -> dict:
    payload = {
        "event_id": event["id"],
        "event_title": event.get("title"),
        "event_starts_at": _iso(policies.event_start(event)),
        "event_ends_at": _iso(policies.event_end(event)),
        "event_timezone": event.get("timezone"),
        "event_city": event.get("city"),
        "subject": f"Evento publicado: {event.get('title') or 'EasyReserves'}",
        "body": (
            f"El evento {event.get('title') or ''} quedó publicado en "
            "EasyReserves."
        ),
    }
    return _enqueue(
        tx,
        type="event.published",
        reference_type="EVENT",
        reference_id=event["id"],
        owner_id=event["company_id"],
        recipient_email=owner.get("email"),
        payload=payload,
        deduplication_key=f"event.published:{event['id']}",
    )


class NotificationService:
    """Contrato de construcción de notificaciones para los servicios."""

    booking_confirmed = staticmethod(booking_confirmed)
    booking_cancelled = staticmethod(booking_cancelled)
    attendance_confirmed = staticmethod(attendance_confirmed)
    event_published = staticmethod(event_published)
