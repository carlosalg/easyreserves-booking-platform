from fastapi import APIRouter

from app.schemas.bookings import BookingIn
from app.services import bookings as bookings_service

router = APIRouter(tags=["bookings"])


@router.post("/events/{event_id}/bookings")
def create_booking(event_id: str, data: BookingIn) -> dict:
    return bookings_service.create_booking(event_id, data)


@router.post("/bookings/{booking_id}/cancel")
def cancel_booking(booking_id: str, customer_id: str) -> dict:
    return bookings_service.cancel_booking(booking_id, customer_id)


@router.get("/bookings/{booking_id}/ticket")
def get_ticket(booking_id: str) -> dict:
    return bookings_service.get_ticket(booking_id)


@router.get("/clients/{customer_id}/bookings")
def list_client_bookings(customer_id: str) -> list[dict]:
    return bookings_service.list_client_bookings(customer_id)
