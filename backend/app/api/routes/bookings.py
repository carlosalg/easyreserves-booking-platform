from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import (
    AuthContext,
    ensure_booking_access,
    ensure_self_or_admin,
    get_current_account,
    require_admin,
    require_client,
    require_idempotency_key,
)
from app.repositories import bookings_repo
from app.schemas.bookings import (
    AdminCancellationIn,
    BookingIn,
    CancellationIn,
)
from app.services import bookings as bookings_service

router = APIRouter(tags=["bookings"])


@router.post("/events/{event_id}/bookings")
def create_booking(
    event_id: str,
    data: BookingIn,
    context: AuthContext = Depends(require_client),
    idempotency_key: str = Depends(require_idempotency_key),
) -> dict:
    # El cliente sale del token. El cuerpo no puede elegir otro titular.
    payload = data.model_copy(update={"customer_id": context.account["id"]})
    return bookings_service.create_booking(
        event_id,
        payload,
        idempotency_key,
    )


@router.post("/bookings/{booking_id}/cancel")
def cancel_booking(
    booking_id: str,
    data: CancellationIn | None = None,
    context: AuthContext = Depends(require_client),
    idempotency_key: str = Depends(require_idempotency_key),
) -> dict:
    return bookings_service.cancel_booking(
        booking_id,
        context.account["id"],
        idempotency_key,
        data.reason if data else None,
    )


@router.post("/admin/bookings/{booking_id}/cancel")
def admin_cancel_booking(
    booking_id: str,
    data: AdminCancellationIn,
    context: AuthContext = Depends(require_admin),
    idempotency_key: str = Depends(require_idempotency_key),
) -> dict:
    return bookings_service.cancel_booking_admin(
        booking_id,
        context.account["id"],
        data.reason,
        idempotency_key,
    )


@router.get("/bookings/{booking_id}/ticket")
def get_ticket(
    booking_id: str,
    context: AuthContext = Depends(get_current_account),
) -> dict:
    booking = bookings_repo.get(booking_id)
    if not booking:
        raise HTTPException(status_code=404, detail="Tiquete no encontrado")
    ensure_booking_access(context, booking)
    return bookings_service.get_ticket(booking_id)


@router.get("/clients/{customer_id}/bookings")
def list_client_bookings(
    customer_id: str,
    context: AuthContext = Depends(get_current_account),
) -> list[dict]:
    ensure_self_or_admin(context, customer_id)
    return bookings_service.list_client_bookings(
        customer_id,
        allow_admin=context.principal.role == "ADMIN",
    )
