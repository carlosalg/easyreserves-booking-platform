import secrets
from threading import RLock
from uuid import uuid4

from fastapi import HTTPException

from app.core.datetime import utc_now
from app.repositories import bookings_repo, events_repo, ledger_repo, users_repo
from app.schemas.bookings import BookingIn

# Descuentos generales aplicables a cualquier evento publicado.
BOOKING_PLANS = {
    "INDIVIDUAL": {"minimum": 1, "discount": 0},
    "PAREJA": {"minimum": 2, "discount": 5},
    "FAMILIAR": {"minimum": 3, "discount": 10},
    "ESCOLAR": {"minimum": 20, "discount": 20},
}

# El almacenamiento en memoria necesita exclusión mutua para que dos hilos no
# lean el mismo cupo y lo incrementen a la vez. En DynamoDB esto se sustituirá
# por una escritura condicional o una transacción.
_booking_lock = RLock()


def create_booking(event_id: str, data: BookingIn) -> dict:
    with _booking_lock:
        event = events_repo.get(event_id)
        user = users_repo.get(data.customer_id)
        if not event or event["status"] != "PUBLISHED":
            raise HTTPException(status_code=404, detail="Evento no disponible")
        if not user or user["role"] != "CLIENT":
            raise HTTPException(status_code=403, detail="Se requiere una cuenta de cliente")
        if event["capacity"] - event["reserved"] < data.quantity:
            raise HTTPException(status_code=409, detail="Cupos insuficientes")
        plan = BOOKING_PLANS[data.kind]
        if data.quantity < plan["minimum"]:
            raise HTTPException(
                status_code=422,
                detail=f"El plan {data.kind} requiere mínimo {plan['minimum']} participante(s)",
            )
        if data.kind == "PAREJA" and data.quantity != 2:
            raise HTTPException(
                status_code=422,
                detail="El plan Pareja es únicamente para 2 participantes",
            )

        event["reserved"] += data.quantity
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
        bookings_repo.put(item["id"], item)
        ledger_repo.put(
            str(uuid4()),
            {
                "event_id": event_id,
                "booking_id": item["id"],
                "type": "SALE",
                "amount": item["total"],
                "currency": event.get("currency", "COP"),
                "status": "PENDING",
                "exchange_snapshot": None,
            },
        )
        return item


def cancel_booking(booking_id: str, customer_id: str) -> dict:
    with _booking_lock:
        item = bookings_repo.get(booking_id)
        if not item or item["status"] != "CONFIRMED":
            raise HTTPException(status_code=404, detail="Reserva activa no encontrada")
        # Control mínimo de propiedad hasta integrar JWT/Cognito: solo el titular cancela su reserva.
        if item["customer_id"] != customer_id:
            raise HTTPException(status_code=403, detail="Solo el titular de la reserva puede cancelarla")
        item["status"] = "CANCELLED"
        event = events_repo.get(item["event_id"])
        if event:
            event["reserved"] -= item["quantity"]
        ledger_repo.put(
            str(uuid4()),
            {
                "event_id": item["event_id"],
                "booking_id": booking_id,
                "type": "CANCELLATION",
                "amount": -item["total"],
                "currency": event.get("currency", "COP") if event else "COP",
                "status": "REVIEW",
            },
        )
        return item


def mark_attendance(company_id: str, booking_id: str) -> dict:
    with _booking_lock:
        company = users_repo.get(company_id)
        booking = bookings_repo.get(booking_id)
        if not company or company.get("role") != "COMPANY":
            raise HTTPException(status_code=403, detail="Empresa no válida")
        if not booking or booking.get("company_id") != company_id:
            raise HTTPException(status_code=404, detail="Reserva no encontrada para esta empresa")
        if booking["status"] != "CONFIRMED":
            raise HTTPException(status_code=409, detail="La reserva no está confirmada")
        booking["status"] = "COMPLETED"
        booking["attended_at"] = utc_now().isoformat()
        return booking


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
        "company_id": booking["company_id"],
        "company": company.get("name"),
        "customer_id": booking["customer_id"],
        "customer": customer.get("name"),
        "quantity": booking["quantity"],
        "kind": booking["kind"],
        "status": booking["status"],
    }
