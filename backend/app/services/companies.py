from uuid import uuid4

from fastapi import HTTPException

from app.core.datetime import utc_now
from app.repositories import bookings_repo, events_repo, ledger_repo, repositories, users_repo
from app.repositories.base import PersistenceBusyError, PersistenceConflictError
from app.schemas.finance import ExpenseIn
from app.services import idempotency as idem
from app.services.events import event_view


def _require_company(company_id: str) -> dict:
    owner = users_repo.get(company_id)
    if not owner or owner["role"] != "COMPANY":
        raise HTTPException(status_code=403, detail="Empresa no encontrada")
    return owner


def dashboard(company_id: str) -> dict:
    _require_company(company_id)

    company_events = [
        event_view(event) for event in events_repo.list_by_company(company_id)
    ]
    company_events.sort(key=lambda event: event.get("date"))
    event_ids = {event["id"] for event in company_events}
    company_bookings = bookings_repo.list_by_company(company_id)
    transactions = ledger_repo.list_by_event_ids(event_ids)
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
        events_repo.list_by_company(company_id),
        key=lambda event: event.get("date"),
    )
    events_by_id = {event["id"]: event for event in company_events}
    transactions = [
        dict(entry)
        for entry in ledger_repo.list_by_event_ids(set(events_by_id))
    ]
    for entry in transactions:
        entry.pop("version", None)
        entry["event_title"] = events_by_id[entry["event_id"]].get("title")
    transactions.sort(key=lambda entry: entry.get("created_at", ""), reverse=True)

    def total(kind: str) -> float:
        return sum(entry["amount"] for entry in transactions if entry["type"] == kind)

    sales = total("SALE")
    cancellations = abs(total("CANCELLATION"))
    expenses = total("EXPENSE")
    company_bookings = bookings_repo.list_by_company(company_id)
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
                "timezone": event.get("timezone"),
                "ends_at": event.get("ends_at"),
                "status": event.get("status"),
                "bookings": sum(
                    1
                    for booking in company_bookings
                    if booking["event_id"] == event["id"]
                    and booking["status"] == "CONFIRMED"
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


def add_expense(
    company_id: str,
    event_id: str,
    data: ExpenseIn,
    idempotency_key: str | None = None,
) -> dict:
    owner_id = company_id
    operation = idem.OPERATION_EXPENSE_CREATE
    request_fingerprint = idem.fingerprint(
        {
            "company_id": company_id,
            "event_id": event_id,
            "payload": data.model_dump(mode="json"),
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
            owner = tx.get_user(company_id)
            if not owner or owner["role"] != "COMPANY":
                raise HTTPException(
                    status_code=403,
                    detail="Empresa no encontrada",
                )
            event = tx.get_event(event_id)
            if not event or event.get("company_id") != company_id:
                raise HTTPException(
                    status_code=404,
                    detail="Evento no encontrado para esta empresa",
                )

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
            entry = tx.put_ledger(entry)
            tx.record_audit(
                "LEDGER",
                ledger_id,
                "EXPENSE_RECORDED",
                company_id,
                {"event_id": event_id, "amount": data.amount},
            )
            response = {
                key: value for key, value in entry.items() if key != "version"
            }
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
            detail="El gasto entró en conflicto con otra solicitud.",
        ) from error
    except PersistenceBusyError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
