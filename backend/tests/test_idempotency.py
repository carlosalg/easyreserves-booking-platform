import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import main
from app.core.datetime import utc_now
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
from app.repositories.dynamodb import DynamoTransaction
from app.repositories.sqlite import SqliteRepositories, SqliteTransaction
from app.schemas.bookings import BookingIn
from app.schemas.events import EventIn
from app.schemas.finance import ExpenseIn
from app.schemas.users import UserIn
from app.services import bookings as bookings_service
from app.services import companies as companies_service
from app.services import events as events_service
from app.services import idempotency as idem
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


def make_event(owner: dict, capacity: int = 10, date=None) -> dict:
    return events_service.create_event(
        EventIn(
            company_id=owner["id"],
            title="Evento idempotente",
            category="Cultura",
            date=date or (datetime.now(timezone.utc) + timedelta(days=10)),
            city="Cali",
            price=100000,
            currency="COP",
            capacity=capacity,
        )
    )


def book(
    event: dict,
    customer: dict,
    key: str | None = None,
    quantity: int = 1,
    kind: str = "INDIVIDUAL",
) -> dict:
    return bookings_service.create_booking(
        event["id"],
        BookingIn(
            customer_id=customer["id"],
            quantity=quantity,
            kind=kind,
        ),
        key,
    )


def local_headers(identity: str) -> dict[str, str]:
    seed_local_data(with_resources=False)
    api = TestClient(main.app)
    response = api.post("/auth/local/login", json={"identity": identity})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_missing_or_invalid_idempotency_key_is_rejected():
    seed_local_data(with_resources=False)
    company_account = identity_for_key("company")
    assert company_account is not None
    payload = {
        "title": "Evento sin clave",
        "category": "Cultura",
        "date": (datetime.now(timezone.utc) + timedelta(days=10)).isoformat(),
        "city": "Cali",
        "price": 1000,
        "capacity": 10,
    }
    api = TestClient(main.app)
    headers = local_headers("company")

    missing = api.post("/events", headers=headers, json=payload)
    assert missing.status_code == 400

    invalid = api.post(
        "/events",
        headers={**headers, "Idempotency-Key": "x"},
        json=payload,
    )
    assert invalid.status_code == 400

    for value in (None, "", "short", "x" * 129, "no spaces allowed"):
        with pytest.raises(HTTPException) as error:
            idem.validate_key(value)
        assert error.value.status_code == 400


def test_booking_replay_same_key_and_mismatch():
    owner, customer = company(), client()
    event = make_event(owner)
    key = "booking-key-0001"

    first = book(event, customer, key)
    second = book(event, customer, key)

    assert first["id"] == second["id"]
    assert events_repo.get(event["id"])["reserved"] == 1
    assert len(bookings_repo.list_by_event(event["id"])) == 1
    assert len(ledger_repo.list_by_event(event["id"])) == 1
    assert len(audit_repo.list_by_entity("BOOKING", first["id"])) == 1

    with pytest.raises(HTTPException) as error:
        book(event, customer, key, quantity=2)
    assert error.value.status_code == 409
    assert events_repo.get(event["id"])["reserved"] == 1
    assert len(bookings_repo.list_by_event(event["id"])) == 1


def test_same_key_is_isolated_between_users():
    owner = company()
    first_customer, second_customer = client("a@example.com"), client("b@example.com")
    event = make_event(owner)
    key = "shared-key-0001"

    first = book(event, first_customer, key)
    second = book(event, second_customer, key)

    assert first["id"] != second["id"]
    assert events_repo.get(event["id"])["reserved"] == 2
    assert len(bookings_repo.list_by_event(event["id"])) == 2


def test_concurrent_same_key_does_not_create_two_bookings():
    owner, customer = company(), client()
    event = make_event(owner, capacity=1)
    key = "concurrent-key-0001"
    barrier = threading.Barrier(2)

    def attempt():
        barrier.wait()
        try:
            return ("ok", book(event, customer, key))
        except HTTPException as error:
            return ("error", error.status_code)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: attempt(), (0, 1)))

    bookings = bookings_repo.list_by_event(event["id"])
    assert len(bookings) == 1
    assert events_repo.get(event["id"])["reserved"] == 1
    successes = [value for status, value in results if status == "ok"]
    if len(successes) == 2:
        assert successes[0]["id"] == successes[1]["id"]
    else:
        assert len(successes) == 1
        assert any(
            status == "error" and value == 409
            for status, value in results
        )


def test_cancel_replay_and_new_key():
    owner, customer = company(), client()
    event = make_event(owner)
    booking = book(event, customer)
    key = "cancel-key-0001"

    first = bookings_service.cancel_booking(booking["id"], customer["id"], key)
    second = bookings_service.cancel_booking(booking["id"], customer["id"], key)

    assert first["status"] == second["status"] == "CANCELLED"
    assert events_repo.get(event["id"])["reserved"] == 0
    ledger = ledger_repo.list_by_event(event["id"])
    assert len([entry for entry in ledger if entry["type"] == "CANCELLATION"]) == 1
    audit = audit_repo.list_by_entity("BOOKING", booking["id"])
    assert len([entry for entry in audit if entry["action"] == "BOOKING_CANCELLED"]) == 1

    with pytest.raises(HTTPException) as error:
        bookings_service.cancel_booking(
            booking["id"],
            customer["id"],
            "cancel-key-0002",
        )
    assert error.value.status_code == 404


def test_attendance_replay_and_new_key():
    owner, customer = company(), client()
    event = make_event(
        owner,
        date=datetime.now(timezone.utc) + timedelta(minutes=30),
    )
    booking = book(event, customer)
    key = "attendance-key-0001"

    first = bookings_service.mark_attendance(owner["id"], booking["id"], key)
    second = bookings_service.mark_attendance(owner["id"], booking["id"], key)

    assert first["status"] == second["status"] == "COMPLETED"
    audit = audit_repo.list_by_entity("BOOKING", booking["id"])
    assert len([entry for entry in audit if entry["action"] == "ATTENDANCE_CONFIRMED"]) == 1

    with pytest.raises(HTTPException) as error:
        bookings_service.mark_attendance(
            owner["id"],
            booking["id"],
            "attendance-key-0002",
        )
    assert error.value.status_code == 409


def test_expense_replay_and_new_key():
    owner = company()
    event = make_event(owner)
    key = "expense-key-0001"
    expense = ExpenseIn(
        description="Sonido",
        amount=25000,
        currency="COP",
    )
    first = companies_service.add_expense(
        owner["id"],
        event["id"],
        expense,
        key,
    )
    second = companies_service.add_expense(
        owner["id"],
        event["id"],
        expense,
        key,
    )

    assert first["id"] == second["id"]
    assert len(ledger_repo.list_by_event(event["id"])) == 1

    third = companies_service.add_expense(
        owner["id"],
        event["id"],
        expense,
        "expense-key-0002",
    )
    assert third["id"] != first["id"]
    assert len(ledger_repo.list_by_event(event["id"])) == 2


def test_event_create_replay():
    owner = company()
    event_data = EventIn(
        company_id=owner["id"],
        title="Evento repetido",
        category="Cultura",
        date=datetime.now(timezone.utc) + timedelta(days=10),
        city="Cali",
        price=1000,
        capacity=10,
    )
    key = "event-key-0001"

    first = events_service.create_event(event_data, key)
    second = events_service.create_event(event_data, key)

    assert first["id"] == second["id"]
    assert len(events_repo.list_by_company(owner["id"])) == 1


def test_failure_does_not_register_key_and_allows_same_key_retry(monkeypatch):
    owner, customer = company(), client()
    event = make_event(owner)
    key = "failure-key-0001"

    def fail_ledger(self, item):
        raise RuntimeError("fallo simulado del ledger")

    with monkeypatch.context() as context:
        context.setattr(SqliteTransaction, "put_ledger", fail_ledger)
        with pytest.raises(RuntimeError):
            book(event, customer, key)

    assert (
        repositories.idempotency.get(
            customer["id"],
            idem.OPERATION_BOOKING_CREATE,
            key,
        )
        is None
    )
    assert events_repo.get(event["id"])["reserved"] == 0
    assert bookings_repo.list_by_event(event["id"]) == []

    retried = book(event, customer, key)
    assert retried["id"]
    assert events_repo.get(event["id"])["reserved"] == 1
    assert len(bookings_repo.list_by_event(event["id"])) == 1


def test_sqlite_idempotency_survives_reopen(tmp_path):
    path = str(tmp_path / "idempotency.sqlite3")
    first = SqliteRepositories(path)
    record = idem.build_record(
        "owner-1",
        idem.OPERATION_BOOKING_CREATE,
        "persisted-key-0001",
        "fingerprint-1",
        {"id": "booking-1"},
    )
    with first.transaction() as tx:
        tx.put_idempotency(record)
    first.close()

    second = SqliteRepositories(path)
    restored = second.idempotency.get(
        "owner-1",
        idem.OPERATION_BOOKING_CREATE,
        "persisted-key-0001",
    )
    assert restored is not None
    assert restored["response"] == {"id": "booking-1"}
    second.close()


def test_expired_sqlite_idempotency_is_not_replayed(tmp_path):
    path = str(tmp_path / "expired-idempotency.sqlite3")
    repos = SqliteRepositories(path)
    record = idem.build_record(
        "owner-1",
        idem.OPERATION_BOOKING_CREATE,
        "expired-key-0001",
        "fingerprint-1",
        {"id": "booking-1"},
    )
    record["expires_at"] = int(utc_now().timestamp()) - 1
    with repos.transaction() as tx:
        tx.put_idempotency(record)

    assert (
        repos.idempotency.get(
            "owner-1",
            idem.OPERATION_BOOKING_CREATE,
            "expired-key-0001",
        )
        is None
    )
    repos.close()


def test_dynamodb_idempotency_uses_conditional_put_and_ttl():
    class FakeTable:
        def __init__(self):
            self.operations = []

        def build_item(self, pk, sk, entity_type, data, **kwargs):
            return {
                "pk": pk,
                "sk": sk,
                "entity_type": entity_type,
                "data": data,
            }

    table = FakeTable()
    transaction = DynamoTransaction(table)
    record = idem.build_record(
        "owner-1",
        idem.OPERATION_BOOKING_CREATE,
        "dynamo-key-0001",
        "fingerprint-1",
        {"id": "booking-1"},
    )
    transaction.put_idempotency(record)

    operation = transaction._operations[0]["Put"]
    assert operation["Item"]["pk"] == "IDEMPOTENCY#owner-1"
    assert operation["Item"]["sk"] == "booking.create#dynamo-key-0001"
    assert operation["Item"]["expires_at"] == record["expires_at"]
    assert "attribute_not_exists(pk)" in operation["ConditionExpression"]
    assert "#expires_at <= :now" in operation["ConditionExpression"]


def test_http_booking_replay_and_payload_conflict():
    seed_local_data(with_resources=False)
    company_account = identity_for_key("company")
    customer_account = identity_for_key("client")
    assert company_account and customer_account
    event = events_service.create_event(
        EventIn(
            company_id=company_account.id,
            title="Evento HTTP",
            category="Cultura",
            date=datetime.now(timezone.utc) + timedelta(days=10),
            city="Cali",
            price=1000,
            capacity=10,
        )
    )
    api = TestClient(main.app)
    headers = {
        **local_headers("client"),
        "Idempotency-Key": "http-booking-key-0001",
    }

    first = api.post(
        f"/events/{event['id']}/bookings",
        headers=headers,
        json={"quantity": 1, "kind": "INDIVIDUAL"},
    )
    second = api.post(
        f"/events/{event['id']}/bookings",
        headers=headers,
        json={"quantity": 1, "kind": "INDIVIDUAL"},
    )

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["id"] == second.json()["id"]
    assert len(bookings_repo.list_by_event(event["id"])) == 1

    conflict = api.post(
        f"/events/{event['id']}/bookings",
        headers=headers,
        json={"quantity": 2, "kind": "INDIVIDUAL"},
    )
    assert conflict.status_code == 409
    assert len(bookings_repo.list_by_event(event["id"])) == 1
