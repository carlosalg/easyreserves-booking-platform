import secrets
from uuid import uuid4

from fastapi import HTTPException

from app.core.datetime import utc_now
from app.core.logging import get_logger
from app.core.metrics import metrics
from app.repositories import (
    bookings_repo,
    events_repo,
    repositories,
    users_repo,
)
from app.repositories.base import PersistenceBusyError, PersistenceConflictError
from app.schemas.bookings import BookingIn
from app.services import idempotency as idem
from app.services import notifications as notification_service
from app.services import policies

# Descuentos generales aplicables a cualquier evento publicado.
logger = get_logger("bookings")

BOOKING_PLANS = {
    "INDIVIDUAL": {"minimum": 1, "discount": 0},
    "PAREJA": {"minimum": 2, "discount": 5},
    "FAMILIAR": {"minimum": 3, "discount": 10},
    "ESCOLAR": {"minimum": 20, "discount": 20},
}


def _conflict_detail(error: PersistenceConflictError) -> str:
    return str(error) or "La operación entró en conflicto con otra solicitud."


def _public_booking(item: dict) -> dict:
    """La versión es un detalle interno de concurrencia, no del contrato API."""

    result = dict(item)
    result.pop("version", None)
    return result


def create_booking(
    event_id: str,
    data: BookingIn,
    idempotency_key: str | None = None,
) -> dict:
    if not data.customer_id:
        raise HTTPException(status_code=422, detail="El cliente es obligatorio")
    owner_id = data.customer_id
    operation = idem.OPERATION_BOOKING_CREATE
    request_fingerprint = idem.fingerprint(
        {
            "event_id": event_id,
            "customer_id": owner_id,
            "quantity": data.quantity,
            "kind": data.kind,
        }
    )
    if idempotency_key:
        replayed = idem.replay(
            owner_id,
            operation,
            idempotency_key,
            request_fingerprint,
        )
        if replayed is not None:
            return replayed
    try:
        with repositories.transaction() as tx:
            if idempotency_key:
                existing = tx.get_idempotency(
                    owner_id,
                    operation,
                    idempotency_key,
                )
                if existing:
                    return idem.replay_or_raise(
                        existing,
                        request_fingerprint,
                    )
            event = tx.get_event(event_id)
            user = tx.get_user(data.customer_id)
            if not event or event["status"] != "PUBLISHED":
                raise HTTPException(status_code=404, detail="Evento no disponible")
            bookable, book_reason = policies.can_book(event)
            if not bookable:
                raise HTTPException(status_code=409, detail=book_reason)
            if not user or user["role"] != "CLIENT":
                raise HTTPException(
                    status_code=403,
                    detail="Se requiere una cuenta de cliente",
                )
            if event["capacity"] - event["reserved"] < data.quantity:
                metrics.increment("bookings.capacity_conflict")
                raise HTTPException(status_code=409, detail="Cupos insuficientes")

            plan = BOOKING_PLANS[data.kind]
            if data.quantity < plan["minimum"]:
                raise HTTPException(
                    status_code=422,
                    detail=(
                        f"El plan {data.kind} requiere mínimo "
                        f"{plan['minimum']} participante(s)"
                    ),
                )
            if data.kind == "PAREJA" and data.quantity != 2:
                raise HTTPException(
                    status_code=422,
                    detail="El plan Pareja es únicamente para 2 participantes",
                )

            event_version = int(event.get("version", 0))
            event["reserved"] += data.quantity
            tx.put_event(
                event,
                expected_version=event_version,
                reservation_delta=data.quantity,
            )

            base_total = event["price"] * data.quantity
            discount_amount = round(base_total * plan["discount"] / 100)
            total = base_total - discount_amount
            item = {
                "id": str(uuid4()),
                "ticket_code": "ER-" + secrets.token_hex(5).upper(),
                "event_id": event_id,
                "company_id": event["company_id"],
                "customer_id": data.customer_id,
                "quantity": data.quantity,
                "kind": data.kind,
                "status": "CONFIRMED",
                "discount_percent": plan["discount"],
                "base_total": base_total,
                "discount_amount": discount_amount,
                "total": total,
                "created_at": utc_now().isoformat(),
            }
            item = tx.put_booking(item, expected_version=None)
            tx.record_audit(
                "BOOKING",
                item["id"],
                "BOOKING_CREATED",
                data.customer_id,
                {"event_id": event_id, "quantity": data.quantity},
            )
            ledger_id = str(uuid4())
            tx.put_ledger(
                {
                    "id": ledger_id,
                    "event_id": event_id,
                    "booking_id": item["id"],
                    "type": "SALE",
                    "amount": item["total"],
                    "currency": event.get("currency", "COP"),
                    "status": "PENDING",
                    "created_at": utc_now().isoformat(),
                    "exchange_snapshot": None,
                }
            )
            notification_service.booking_confirmed(tx, item, user, event)
            response = _public_booking(item)
            if idempotency_key:
                tx.put_idempotency(
                    idem.build_record(
                        owner_id,
                        operation,
                        idempotency_key,
                        request_fingerprint,
                        response,
                    )
                )
            metrics.increment("bookings.created", labels={"kind": data.kind})
            logger.info(
                "booking_created",
                extra={
                    "operation": "booking.create",
                    "booking_id": item["id"],
                    "event_id": event_id,
                },
            )
            return response
    except PersistenceConflictError as error:
        metrics.increment(
            "bookings.conflict", labels={"operation": "create"}
        )
        if idempotency_key:
            replayed = idem.replay(
                owner_id,
                operation,
                idempotency_key,
                request_fingerprint,
            )
            if replayed is not None:
                return replayed
            if "Cupos insuficientes" not in str(error):
                raise idem.in_progress() from error
        raise HTTPException(status_code=409, detail=_conflict_detail(error)) from error
    except PersistenceBusyError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error


def _cancel_booking_transaction(
    tx,
    booking_id: str,
    actor_id: str,
    *,
    reason: str | None,
    administrative: bool,
) -> dict:
    item = tx.get_booking(booking_id)
    if not item or item.get("status") == "CANCELLED":
        raise HTTPException(
            status_code=404,
            detail="Reserva activa no encontrada",
        )
    if item.get("status") == "COMPLETED":
        raise HTTPException(
            status_code=409,
            detail="La asistencia ya fue confirmada; no se puede cancelar.",
        )
    if item.get("status") != "CONFIRMED":
        raise HTTPException(
            status_code=409,
            detail="La reserva no está activa.",
        )
    if not administrative and item["customer_id"] != actor_id:
        raise HTTPException(
            status_code=403,
            detail="Solo el titular de la reserva puede cancelarla",
        )

    event = tx.get_event(item["event_id"])
    if not event:
        raise HTTPException(
            status_code=409,
            detail="El evento asociado a la reserva no existe",
        )
    allowed, block_reason = policies.can_cancel(
        event,
        item,
        administrative=administrative,
    )
    if not allowed:
        raise HTTPException(status_code=409, detail=block_reason)

    booking_version = int(item.get("version", 0))
    event_version = int(event.get("version", 0))
    item["status"] = "CANCELLED"
    event["reserved"] -= item["quantity"]
    item = tx.put_booking(
        item,
        expected_version=booking_version,
        expected_status="CONFIRMED",
    )
    tx.put_event(
        event,
        expected_version=event_version,
        reservation_delta=-item["quantity"],
    )
    tx.record_audit(
        "BOOKING",
        booking_id,
        "BOOKING_CANCELLED_ADMIN" if administrative else "BOOKING_CANCELLED",
        actor_id,
        {
            "event_id": item["event_id"],
            "previous_status": "CONFIRMED",
            "new_status": "CANCELLED",
            "reason": reason,
            "administrative_exception": administrative,
            "event_started": policies.event_is_started(event),
            "cancellation_deadline": policies.cancellation_deadline(
                event
            ).isoformat(),
        },
    )
    ledger_id = str(uuid4())
    tx.put_ledger(
        {
            "id": ledger_id,
            "event_id": item["event_id"],
            "booking_id": booking_id,
            "type": "CANCELLATION",
            "amount": -item["total"],
            "currency": event.get("currency", "COP"),
            "status": "REVIEW",
            "created_at": utc_now().isoformat(),
        }
    )
    customer = tx.get_user(item["customer_id"]) or {}
    notification_service.booking_cancelled(
        tx,
        item,
        customer,
        event,
        reason=reason,
        administrative=administrative,
    )
    return _public_booking(item)


def _cancel_after_conflict(booking_id: str, error: Exception) -> None:
    current = bookings_repo.get(booking_id)
    if not current or current.get("status") == "CANCELLED":
        raise HTTPException(
            status_code=404,
            detail="Reserva activa no encontrada",
        ) from error
    if current.get("status") == "COMPLETED":
        raise HTTPException(
            status_code=409,
            detail="La asistencia ya fue confirmada; no se puede cancelar.",
        ) from error
    raise HTTPException(status_code=409, detail=_conflict_detail(error)) from error


def cancel_booking(
    booking_id: str,
    customer_id: str,
    idempotency_key: str | None = None,
    reason: str | None = None,
) -> dict:
    owner_id = customer_id
    operation = idem.OPERATION_BOOKING_CANCEL
    clean_reason = reason.strip() if reason else None
    request_fingerprint = idem.fingerprint(
        {
            "booking_id": booking_id,
            "customer_id": customer_id,
            "reason": clean_reason,
        }
    )
    if idempotency_key:
        replayed = idem.replay(
            owner_id,
            operation,
            idempotency_key,
            request_fingerprint,
        )
        if replayed is not None:
            return replayed
    try:
        with repositories.transaction() as tx:
            if idempotency_key:
                existing = tx.get_idempotency(
                    owner_id,
                    operation,
                    idempotency_key,
                )
                if existing:
                    return idem.replay_or_raise(
                        existing,
                        request_fingerprint,
                    )
            response = _cancel_booking_transaction(
                tx,
                booking_id,
                customer_id,
                reason=clean_reason,
                administrative=False,
            )
            if idempotency_key:
                tx.put_idempotency(
                    idem.build_record(
                        owner_id,
                        operation,
                        idempotency_key,
                        request_fingerprint,
                        response,
                    )
                )
            metrics.increment("bookings.cancelled", labels={"mode": "client"})
            logger.info(
                "booking_cancelled",
                extra={
                    "operation": "booking.cancel",
                    "booking_id": booking_id,
                    "event_id": response.get("event_id"),
                },
            )
            return response
    except PersistenceConflictError as error:
        if idempotency_key:
            replayed = idem.replay(
                owner_id,
                operation,
                idempotency_key,
                request_fingerprint,
            )
            if replayed is not None:
                return replayed
        _cancel_after_conflict(booking_id, error)
        raise AssertionError("inalcanzable")
    except PersistenceBusyError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error


def cancel_booking_admin(
    booking_id: str,
    admin_id: str,
    reason: str,
    idempotency_key: str | None = None,
) -> dict:
    owner_id = admin_id
    operation = idem.OPERATION_BOOKING_CANCEL_ADMIN
    clean_reason = reason.strip()
    request_fingerprint = idem.fingerprint(
        {
            "booking_id": booking_id,
            "admin_id": admin_id,
            "reason": clean_reason,
        }
    )
    if idempotency_key:
        replayed = idem.replay(
            owner_id,
            operation,
            idempotency_key,
            request_fingerprint,
        )
        if replayed is not None:
            return replayed
    try:
        with repositories.transaction() as tx:
            if idempotency_key:
                existing = tx.get_idempotency(
                    owner_id,
                    operation,
                    idempotency_key,
                )
                if existing:
                    return idem.replay_or_raise(
                        existing,
                        request_fingerprint,
                    )
            response = _cancel_booking_transaction(
                tx,
                booking_id,
                admin_id,
                reason=clean_reason,
                administrative=True,
            )
            if idempotency_key:
                tx.put_idempotency(
                    idem.build_record(
                        owner_id,
                        operation,
                        idempotency_key,
                        request_fingerprint,
                        response,
                    )
                )
            metrics.increment("bookings.cancelled", labels={"mode": "admin"})
            logger.info(
                "booking_cancelled_admin",
                extra={
                    "operation": "booking.cancel.admin",
                    "booking_id": booking_id,
                    "event_id": response.get("event_id"),
                },
            )
            return response
    except PersistenceConflictError as error:
        if idempotency_key:
            replayed = idem.replay(
                owner_id,
                operation,
                idempotency_key,
                request_fingerprint,
            )
            if replayed is not None:
                return replayed
        _cancel_after_conflict(booking_id, error)
        raise AssertionError("inalcanzable")
    except PersistenceBusyError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error


def mark_attendance(
    company_id: str,
    booking_id: str,
    idempotency_key: str | None = None,
) -> dict:
    owner_id = company_id
    operation = idem.OPERATION_BOOKING_ATTENDANCE
    request_fingerprint = idem.fingerprint(
        {"booking_id": booking_id, "company_id": company_id}
    )
    if idempotency_key:
        replayed = idem.replay(
            owner_id,
            operation,
            idempotency_key,
            request_fingerprint,
        )
        if replayed is not None:
            return replayed
    try:
        with repositories.transaction() as tx:
            if idempotency_key:
                existing = tx.get_idempotency(
                    owner_id,
                    operation,
                    idempotency_key,
                )
                if existing:
                    return idem.replay_or_raise(
                        existing,
                        request_fingerprint,
                    )
            company = tx.get_user(company_id)
            booking = tx.get_booking(booking_id)
            if not company or company.get("role") != "COMPANY":
                raise HTTPException(status_code=403, detail="Empresa no válida")
            if not booking or booking.get("company_id") != company_id:
                raise HTTPException(
                    status_code=404,
                    detail="Reserva no encontrada para esta empresa",
                )
            if booking["status"] != "CONFIRMED":
                raise HTTPException(
                    status_code=409,
                    detail="La reserva no está confirmada",
                )
            event = tx.get_event(booking["event_id"])
            if not event:
                raise HTTPException(
                    status_code=409,
                    detail="El evento asociado a la reserva no existe",
                )
            allowed, block_reason = policies.can_attend(event, booking)
            if not allowed:
                raise HTTPException(status_code=409, detail=block_reason)
            booking_version = int(booking.get("version", 0))
            attended_at = utc_now().isoformat()
            attendance_closes_at = policies.attendance_closes_at(event)
            booking["status"] = "COMPLETED"
            booking["attended_at"] = attended_at
            booking = tx.put_booking(
                booking,
                expected_version=booking_version,
                expected_status="CONFIRMED",
            )
            tx.record_audit(
                "BOOKING",
                booking_id,
                "ATTENDANCE_CONFIRMED",
                company_id,
                {
                    "event_id": booking["event_id"],
                    "previous_status": "CONFIRMED",
                    "new_status": "COMPLETED",
                    "attended_at": attended_at,
                    "event_started": policies.event_is_started(event),
                    "attendance_opens_at": policies.attendance_opens_at(
                        event
                    ).isoformat(),
                    "attendance_closes_at": (
                        attendance_closes_at.isoformat()
                        if attendance_closes_at
                        else None
                    ),
                    "event_ends_at": (
                        policies.event_end(event).isoformat()
                        if policies.event_end(event)
                        else None
                    ),
                },
            )
            customer = tx.get_user(booking["customer_id"]) or {}
            notification_service.attendance_confirmed(
                tx,
                booking,
                customer,
                event,
                attended_at=attended_at,
            )
            response = _public_booking(booking)
            if idempotency_key:
                tx.put_idempotency(
                    idem.build_record(
                        owner_id,
                        operation,
                        idempotency_key,
                        request_fingerprint,
                        response,
                    )
                )
            metrics.increment("bookings.attendance_confirmed")
            logger.info(
                "attendance_confirmed",
                extra={
                    "operation": "booking.attendance",
                    "booking_id": booking_id,
                    "event_id": booking["event_id"],
                },
            )
            return response
    except PersistenceConflictError as error:
        if idempotency_key:
            replayed = idem.replay(
                owner_id,
                operation,
                idempotency_key,
                request_fingerprint,
            )
            if replayed is not None:
                return replayed
        raise HTTPException(
            status_code=409,
            detail="La reserva cambió de estado; vuelve a intentarlo.",
        ) from error
    except PersistenceBusyError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error


def get_ticket(booking_id: str) -> dict:
    booking = bookings_repo.get(booking_id)
    if not booking:
        raise HTTPException(status_code=404, detail="Tiquete no encontrado")
    event = events_repo.get(booking["event_id"]) or {}
    company = users_repo.get(booking["company_id"]) or {}
    customer = users_repo.get(booking["customer_id"]) or {}
    # El tiquete contiene referencias verificables; no expone el documento personal.
    return {
        "ticket_code": booking["ticket_code"],
        "booking_id": booking["id"],
        "event_id": booking["event_id"],
        "event": event.get("title"),
        "event_date": policies.event_start(event) if event else None,
        "event_ends_at": (
            policies.event_end(event).isoformat()
            if event and policies.event_end(event)
            else None
        ),
        "event_timezone": event.get("timezone") if event else None,
        "event_city": event.get("city"),
        "event_image": event.get("image"),
        "company_id": booking["company_id"],
        "company": company.get("name"),
        "customer_id": booking["customer_id"],
        "customer": customer.get("name"),
        "quantity": booking["quantity"],
        "kind": booking["kind"],
        "status": booking["status"],
        "total": booking.get("total"),
        "currency": event.get("currency", "COP"),
        "discount_percent": booking.get("discount_percent", 0),
        "created_at": booking.get("created_at"),
        "attended_at": booking.get("attended_at"),
    }


def _event_summary(event: dict | None) -> dict | None:
    if not event:
        return None
    starts_at = policies.event_start(event)
    ends_at = policies.event_end(event)
    summary = {
        "id": event["id"],
        "title": event["title"],
        "date": starts_at,
        "starts_at": starts_at.isoformat(),
        "ends_at": ends_at.isoformat() if ends_at else None,
        "timezone": event.get("timezone"),
        "city": event.get("city"),
        "category": event.get("category"),
        "image": event.get("image"),
        "price": event.get("price"),
        "currency": event.get("currency", "COP"),
        "company_id": event.get("company_id"),
    }
    summary.update(policies.event_policy_view(event))
    return summary


def list_client_bookings(customer_id: str, allow_admin: bool = False) -> list[dict]:
    user = users_repo.get(customer_id)
    if not user:
        raise HTTPException(status_code=404, detail="Cuenta no encontrada")
    if user["role"] != "CLIENT" and not allow_admin:
        raise HTTPException(status_code=403, detail="Se requiere una cuenta de cliente")

    result = []
    for booking in bookings_repo.list_by_customer(customer_id):
        event = events_repo.get(booking["event_id"])
        company = users_repo.get(booking.get("company_id", "")) or {}
        item = dict(booking)
        item.pop("version", None)
        item["event"] = _event_summary(event)
        item.update(
            policies.booking_policy_view(
                booking,
                event,
                allow_cancel=True,
                allow_attendance=False,
            )
        )
        item["company"] = {"id": company.get("id"), "name": company.get("name")}
        result.append(item)
    result.sort(key=lambda item: item.get("created_at", ""), reverse=True)
    return result


def list_company_bookings(company_id: str) -> list[dict]:
    company = users_repo.get(company_id)
    if not company or company.get("role") != "COMPANY":
        raise HTTPException(status_code=403, detail="Empresa no válida")

    result = []
    for booking in bookings_repo.list_by_company(company_id):
        event = events_repo.get(booking["event_id"])
        customer = users_repo.get(booking["customer_id"]) or {}
        item = dict(booking)
        item.pop("version", None)
        item["event"] = _event_summary(event)
        item.update(
            policies.booking_policy_view(
                booking,
                event,
                allow_cancel=False,
                allow_attendance=True,
            )
        )
        # Solo el nombre: el correo y el documento no se envían al panel.
        item["customer"] = {"id": customer.get("id"), "name": customer.get("name")}
        result.append(item)
    result.sort(key=lambda item: item.get("created_at", ""), reverse=True)
    return result
