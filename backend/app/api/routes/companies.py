from fastapi import APIRouter, Depends

from app.api.deps import (
    AuthContext,
    ensure_company_access,
    get_current_account,
    require_idempotency_key,
)
from app.schemas.finance import ExpenseIn
from app.services import bookings as bookings_service
from app.services import companies as companies_service

router = APIRouter(tags=["companies"])


@router.get("/companies/{company_id}/dashboard")
def company_dashboard(
    company_id: str,
    context: AuthContext = Depends(get_current_account),
) -> dict:
    ensure_company_access(context, company_id)
    return companies_service.dashboard(company_id)


@router.get("/companies/{company_id}/bookings")
def company_bookings(
    company_id: str,
    context: AuthContext = Depends(get_current_account),
) -> list[dict]:
    ensure_company_access(context, company_id)
    return bookings_service.list_company_bookings(company_id)


@router.get("/companies/{company_id}/finance")
def company_finance(
    company_id: str,
    context: AuthContext = Depends(get_current_account),
) -> dict:
    ensure_company_access(context, company_id)
    return companies_service.finance(company_id)


@router.post("/companies/{company_id}/events/{event_id}/expenses")
def add_expense(
    company_id: str,
    event_id: str,
    data: ExpenseIn,
    context: AuthContext = Depends(get_current_account),
    idempotency_key: str = Depends(require_idempotency_key),
) -> dict:
    ensure_company_access(context, company_id)
    return companies_service.add_expense(
        company_id,
        event_id,
        data,
        idempotency_key,
    )


@router.post("/companies/{company_id}/bookings/{booking_id}/attendance")
def mark_attendance(
    company_id: str,
    booking_id: str,
    context: AuthContext = Depends(get_current_account),
    idempotency_key: str = Depends(require_idempotency_key),
) -> dict:
    ensure_company_access(context, company_id)
    return bookings_service.mark_attendance(
        company_id,
        booking_id,
        idempotency_key,
    )
