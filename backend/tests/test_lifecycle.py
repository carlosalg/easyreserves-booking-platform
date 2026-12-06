from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import main
from app.core.local_auth import identity_for_key
from app.repositories import (
    audit_repo,
    bookings_repo,
    events_repo,
    favorites_repo,
    ledger_repo,
    repositories,
    reviews_repo,
    users_repo,
)
from app.schemas.bookings import BookingIn
from app.schemas.events import EventIn
from app.schemas.users import UserIn
from app.services import bookings as bookings_service
from app.services import events as events_service
from app.services import policies
from app.services import users as users_service
from app.services.local_seed import seed_local_data


@pytest.fixture(autouse=True)
def reset_state():
    users_repo.clear()
    events_repo.clear()
    bookings_repo.clear()
    ledger_repo.clear()
    reviews_repo.clear()
    favorites_repo.clear()
    audit_repo.clear()
    repositories.idempotency.clear()
    repositories.notifications.clear()


def company(email: str = "empresa@example.com") -> dict:
    return users_service.create_user(
        UserIn(
            name="Empresa",
            email=email,
            role="COMPANY",
            country="Colombia",
            department="Valle del Cauca",
            city="Cali",
        )
    )


def client(email: str = "cliente@example.com") -> dict:
    return users_service.create_user(
        UserIn(
            name="Cliente",
            email=email,
            role="CLIENT",
            country="Colombia",
            department="Valle del Cauca",
            city="Cali",
        )
    )


def admin() -> dict:
    account = {
        "id": "admin-1",
        "name": "Administración",
        "email": "admin@example.com",
        "role": "ADMIN",
        "country": "Colombia",
        "department": "Valle del Cauca",
        "city": "Cali",
        "bio": "",
        "avatar": None,
        "show_activity": False,
        "currency": "COP",
    }
    users_repo.put(account["id"], account)
    return account


def make_event(
    owner: dict,
    date=None,
    capacity: int = 10,
    ends_at=None,
    timezone_name: str = "America/Bogota",
) -> dict:
    starts = date or (datetime.now(timezone.utc) + timedelta(days=10))
    ends = ends_at or (starts + timedelta(hours=2))
    return events_service.create_event(
        EventIn(
            company_id=owner["id"],
            title="Evento de ciclo de vida",
            category="Cultura",
            starts_at=starts,
            ends_at=ends,
            timezone=timezone_name,
            city="Cali",
            price=100000,
            currency="COP",
            capacity=capacity,
        )
    )


def book(event: dict, customer: dict, quantity: int = 1) -> dict:
    return bookings_service.create_booking(
        event["id"],
        BookingIn(customer_id=customer["id"], quantity=quantity),
    )


def local_headers(identity: str) -> dict[str, str]:
    seed_local_data(with_resources=False)
    api = TestClient(main.app)
    response = api.post("/auth/local/login", json={"identity": identity})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_cancel_before_cutoff_releases_capacity():
    owner, customer = company(), client()
    event = make_event(owner)
    booking = book(event, customer, 1)

    cancelled = bookings_service.cancel_booking(
        booking["id"],
        customer["id"],
        "lifecycle-cancel-0001",
        "Cambio de planes",
    )

    assert cancelled["status"] == "CANCELLED"
    assert events_repo.get(event["id"])["reserved"] == 0
    audit = next(
        entry
        for entry in audit_repo.list_by_entity("BOOKING", booking["id"])
        if entry["action"] == "BOOKING_CANCELLED"
    )
    assert audit["details"]["reason"] == "Cambio de planes"
    assert audit["details"]["administrative_exception"] is False


def test_client_cannot_cancel_after_cutoff():
    owner, customer = company(), client()
    event = make_event(
        owner,
        date=datetime.now(timezone.utc) + timedelta(hours=1),
    )
    booking = book(event, customer, 1)

    with pytest.raises(HTTPException) as error:
        bookings_service.cancel_booking(
            booking["id"],
            customer["id"],
            "lifecycle-cutoff-0001",
        )

    assert error.value.status_code == 409
    assert events_repo.get(event["id"])["reserved"] == 1
    assert ledger_repo.list_by_event(event["id"])[0]["type"] == "SALE"


def test_client_cannot_cancel_after_event_started(monkeypatch):
    owner, customer = company(), client()
    event = make_event(
        owner,
        date=datetime.now(timezone.utc) + timedelta(hours=1),
    )
    booking = book(event, customer, 1)
    future = datetime.now(timezone.utc) + timedelta(hours=2)
    monkeypatch.setattr(policies, "utc_now", lambda: future)

    with pytest.raises(HTTPException) as error:
        bookings_service.cancel_booking(
            booking["id"],
            customer["id"],
            "lifecycle-started-0001",
        )

    assert error.value.status_code == 409
    assert events_repo.get(event["id"])["reserved"] == 1


def test_cancelled_booking_is_not_active_and_does_not_release_twice():
    owner, customer = company(), client()
    event = make_event(owner)
    booking = book(event, customer, 2)
    bookings_service.cancel_booking(
        booking["id"],
        customer["id"],
        "lifecycle-repeat-0001",
    )

    with pytest.raises(HTTPException) as error:
        bookings_service.cancel_booking(
            booking["id"],
            customer["id"],
            "lifecycle-repeat-0002",
        )

    assert error.value.status_code == 404
    assert events_repo.get(event["id"])["reserved"] == 0
    assert len(
        [
            entry
            for entry in ledger_repo.list_by_event(event["id"])
            if entry["type"] == "CANCELLATION"
        ]
    ) == 1


def test_cancelled_slot_can_be_booked_again():
    owner, first_customer = company(), client("a@example.com")
    second_customer = client("b@example.com")
    event = make_event(owner, capacity=1)
    booking = book(event, first_customer, 1)
    bookings_service.cancel_booking(
        booking["id"],
        first_customer["id"],
        "lifecycle-release-0001",
    )

    replacement = book(event, second_customer, 1)
    assert replacement["id"] != booking["id"]
    assert events_repo.get(event["id"])["reserved"] == 1


def test_client_cannot_cancel_completed_attendance():
    owner, customer = company(), client()
    event = make_event(
        owner,
        date=datetime.now(timezone.utc) + timedelta(minutes=30),
    )
    booking = book(event, customer, 1)
    bookings_service.mark_attendance(
        owner["id"],
        booking["id"],
        "lifecycle-attendance-0001",
    )

    with pytest.raises(HTTPException) as error:
        bookings_service.cancel_booking(
            booking["id"],
            customer["id"],
            "lifecycle-completed-0001",
        )

    assert error.value.status_code == 409
    assert events_repo.get(event["id"])["reserved"] == 1


def test_attendance_before_window_is_rejected():
    owner, customer = company(), client()
    event = make_event(owner)
    booking = book(event, customer, 1)

    with pytest.raises(HTTPException) as error:
        bookings_service.mark_attendance(
            owner["id"],
            booking["id"],
            "lifecycle-early-0001",
        )

    assert error.value.status_code == 409
    assert bookings_repo.get(booking["id"])["status"] == "CONFIRMED"


def test_attendance_after_window_is_rejected(monkeypatch):
    owner, customer = company(), client()
    event = make_event(owner)
    booking = book(event, customer, 1)
    future = datetime.now(timezone.utc) + timedelta(days=12)
    monkeypatch.setattr(policies, "utc_now", lambda: future)

    with pytest.raises(HTTPException) as error:
        bookings_service.mark_attendance(
            owner["id"],
            booking["id"],
            "lifecycle-late-0001",
        )

    assert error.value.status_code == 409
    assert bookings_repo.get(booking["id"])["status"] == "CONFIRMED"


def test_attendance_on_cancelled_booking_is_rejected():
    owner, customer = company(), client()
    event = make_event(owner)
    booking = book(event, customer, 1)
    bookings_service.cancel_booking(
        booking["id"],
        customer["id"],
        "lifecycle-cancelled-0001",
    )

    with pytest.raises(HTTPException) as error:
        bookings_service.mark_attendance(
            owner["id"],
            booking["id"],
            "lifecycle-cancelled-0002",
        )

    assert error.value.status_code == 409
    assert bookings_repo.get(booking["id"])["status"] == "CANCELLED"


def test_new_booking_after_event_started_is_rejected(monkeypatch):
    owner, customer = company(), client()
    event = make_event(
        owner,
        date=datetime.now(timezone.utc) + timedelta(minutes=30),
    )
    future = datetime.now(timezone.utc) + timedelta(hours=1)
    monkeypatch.setattr(policies, "utc_now", lambda: future)

    with pytest.raises(HTTPException) as error:
        book(event, customer, 1)

    assert error.value.status_code == 409
    assert bookings_repo.list_by_event(event["id"]) == []


def test_admin_can_cancel_after_cutoff_and_audit_exception():
    owner, customer, admin_account = company(), client(), admin()
    event = make_event(
        owner,
        date=datetime.now(timezone.utc) + timedelta(hours=1),
    )
    booking = book(event, customer, 1)

    cancelled = bookings_service.cancel_booking_admin(
        booking["id"],
        admin_account["id"],
        "Cancelación administrativa por cierre del recinto",
        "lifecycle-admin-0001",
    )

    assert cancelled["status"] == "CANCELLED"
    assert events_repo.get(event["id"])["reserved"] == 0
    audit = next(
        entry
        for entry in audit_repo.list_by_entity("BOOKING", booking["id"])
        if entry["action"] == "BOOKING_CANCELLED_ADMIN"
    )
    assert audit["details"]["administrative_exception"] is True
    assert audit["details"]["reason"].startswith("Cancelación administrativa")
    assert len(
        [
            entry
            for entry in ledger_repo.list_by_event(event["id"])
            if entry["type"] == "CANCELLATION"
        ]
    ) == 1


def test_admin_cancellation_is_idempotent():
    owner, customer, admin_account = company(), client(), admin()
    event = make_event(
        owner,
        date=datetime.now(timezone.utc) + timedelta(hours=1),
    )
    booking = book(event, customer, 1)
    key = "lifecycle-admin-idem-0001"

    first = bookings_service.cancel_booking_admin(
        booking["id"],
        admin_account["id"],
        "Cierre administrativo del recinto",
        key,
    )
    second = bookings_service.cancel_booking_admin(
        booking["id"],
        admin_account["id"],
        "Cierre administrativo del recinto",
        key,
    )

    assert first["id"] == second["id"]
    audit = audit_repo.list_by_entity("BOOKING", booking["id"])
    assert len(
        [entry for entry in audit if entry["action"] == "BOOKING_CANCELLED_ADMIN"]
    ) == 1


def test_admin_cannot_cancel_completed_booking():
    owner, customer, admin_account = company(), client(), admin()
    event = make_event(
        owner,
        date=datetime.now(timezone.utc) + timedelta(minutes=30),
    )
    booking = book(event, customer, 1)
    bookings_service.mark_attendance(
        owner["id"],
        booking["id"],
        "lifecycle-admin-completed-0001",
    )

    with pytest.raises(HTTPException) as error:
        bookings_service.cancel_booking_admin(
            booking["id"],
            admin_account["id"],
            "Intento administrativo sobre asistencia confirmada",
            "lifecycle-admin-completed-0002",
        )

    assert error.value.status_code == 409
    assert bookings_repo.get(booking["id"])["status"] == "COMPLETED"


def test_admin_cancellation_route_requires_admin_and_idempotency_key():
    seed_local_data(with_resources=False)
    company_identity = identity_for_key("company")
    customer_identity = identity_for_key("client")
    assert company_identity and customer_identity
    company_account = users_repo.get(company_identity.id)
    customer_account = users_repo.get(customer_identity.id)
    assert company_account and customer_account
    event = make_event(
        company_account,
        date=datetime.now(timezone.utc) + timedelta(hours=1),
    )
    booking = book(event, customer_account, 1)
    api = TestClient(main.app)
    admin_headers = local_headers("admin")

    response = api.post(
        f"/admin/bookings/{booking['id']}/cancel",
        headers={
            **admin_headers,
            "Idempotency-Key": "lifecycle-admin-route-0001",
        },
        json={"reason": "Cierre administrativo del recinto"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "CANCELLED"
    assert events_repo.get(event["id"])["reserved"] == 0
