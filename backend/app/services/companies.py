from uuid import uuid4

from fastapi import HTTPException

from app.core.datetime import utc_now
from app.repositories import bookings_repo, events_repo, ledger_repo, users_repo
from app.schemas.finance import ExpenseIn
from app.services.events import event_view


def _require_company(company_id: str) -> dict:
    owner = users_repo.get(company_id)
    if not owner or owner["role"] != "COMPANY":
        raise HTTPException(status_code=403, detail="Empresa no encontrada")
    return owner


def dashboard(company_id: str) -> dict:
    _require_company(company_id)

    company_events = [
        event_view(event)
        for event in events_repo.all()
        if event["company_id"] == company_id
    ]
    company_events.sort(key=lambda event: event.get("date"))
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


def finance(company_id: str) -> dict:
    """Resumen financiero construido a partir de los movimientos reales.

    Las ventas se registran como pendientes: no equivalen a dinero cobrado. La
    cancelación aparece como importe negativo y requiere revisión.
    """

    owner = _require_company(company_id)
    company_events = sorted(
        (event for event in events_repo.all() if event["company_id"] == company_id),
        key=lambda event: event.get("date"),
    )
    events_by_id = {event["id"]: event for event in company_events}
    transactions = [
        dict(entry) for entry in ledger_repo.all() if entry["event_id"] in events_by_id
    ]
    for entry in transactions:
        entry["event_title"] = events_by_id[entry["event_id"]].get("title")
    transactions.sort(key=lambda entry: entry.get("created_at", ""), reverse=True)

    def total(kind: str) -> float:
        return sum(entry["amount"] for entry in transactions if entry["type"] == kind)

    sales = total("SALE")
    cancellations = abs(total("CANCELLATION"))
    expenses = total("EXPENSE")
    event_rows = []
    for event in company_events:
        event_transactions = [entry for entry in transactions if entry["event_id"] == event["id"]]
        event_sales = sum(entry["amount"] for entry in event_transactions if entry["type"] == "SALE")
        event_cancelled = abs(
            sum(entry["amount"] for entry in event_transactions if entry["type"] == "CANCELLATION")
        )
        event_expenses = sum(
            entry["amount"] for entry in event_transactions if entry["type"] == "EXPENSE"
        )
        event_rows.append(
            {
                "id": event["id"],
                "title": event.get("title"),
                "date": event.get("date"),
                "status": event.get("status"),
                "bookings": sum(
                    1
                    for booking in bookings_repo.all()
                    if booking["event_id"] == event["id"] and booking["status"] == "CONFIRMED"
                ),
                "sales": event_sales,
                "cancellations": event_cancelled,
                "expenses": event_expenses,
                "net": event_sales - event_cancelled - event_expenses,
            }
        )

    return {
        "currency": owner.get("currency", "COP"),
        "summary": {
            "sales": sales,
            "cancellations": cancellations,
            "expenses": expenses,
            "net": sales - cancellations - expenses,
        },
        "events": event_rows,
        "transactions": transactions,
    }


def add_expense(company_id: str, event_id: str, data: ExpenseIn) -> dict:
    _require_company(company_id)
    event = events_repo.get(event_id)
    if not event or event.get("company_id") != company_id:
        raise HTTPException(status_code=404, detail="Evento no encontrado para esta empresa")

    ledger_id = str(uuid4())
    entry = {
        "id": ledger_id,
        "event_id": event_id,
        "booking_id": None,
        "type": "EXPENSE",
        "description": data.description.strip(),
        "amount": data.amount,
        "currency": data.currency or event.get("currency", "COP"),
        "status": "RECORDED",
        "created_at": utc_now().isoformat(),
        "exchange_snapshot": None,
    }
    ledger_repo.put(ledger_id, entry)
    return entry
