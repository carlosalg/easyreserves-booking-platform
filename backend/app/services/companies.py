from fastapi import HTTPException

from app.repositories import bookings_repo, events_repo, ledger_repo, users_repo


def dashboard(company_id: str) -> dict:
    owner = users_repo.get(company_id)
    if not owner or owner["role"] != "COMPANY":
        raise HTTPException(status_code=403, detail="Empresa no encontrada")

    company_events = [event for event in events_repo.all() if event["company_id"] == company_id]
    event_ids = {event["id"] for event in company_events}
    company_bookings = [b for b in bookings_repo.all() if b["event_id"] in event_ids]
    transactions = [t for t in ledger_repo.all() if t["event_id"] in event_ids]
    return {
        "events": company_events,
        "active_bookings": sum(b["status"] == "CONFIRMED" for b in company_bookings),
        "attendee_reservations": sum(
            b["quantity"] for b in company_bookings if b["status"] == "CONFIRMED"
        ),
        "cancelled": sum(b["status"] == "CANCELLED" for b in company_bookings),
        "recorded_sales": sum(t["amount"] for t in transactions if t["type"] == "SALE"),
    }
