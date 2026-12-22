import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException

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
from app.repositories.base import PersistenceConflictError
from app.repositories.dynamodb import DynamoTransaction
from app.repositories.sqlite import SqliteRepositories, SqliteTransaction
from app.schemas.bookings import BookingIn
from app.schemas.events import EventIn
from app.schemas.reviews import ReviewIn
from app.schemas.users import UserIn
from app.services import bookings as bookings_service
from app.services import events as events_service
from app.services import favorites as favorites_service
from app.services import reviews as reviews_service
from app.services import users as users_service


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


def make_event(owner: dict, capacity: int = 10, *, minutes: int = 60 * 24 * 10) -> dict:
    return events_service.create_event(
        EventIn(
            company_id=owner["id"],
            title="Evento concurrente",
            category="Cultura",
            date=datetime.now(timezone.utc) + timedelta(minutes=minutes),
            city="Cali",
            price=100000,
            currency="COP",
            capacity=capacity,
        )
    )


def book(event: dict, customer: dict, quantity: int = 1, kind: str = "INDIVIDUAL") -> dict:
    return bookings_service.create_booking(
        event["id"],
        BookingIn(
            customer_id=customer["id"],
            quantity=quantity,
            kind=kind,
        ),
    )


def _run_two(call_a, call_b):
    barrier = threading.Barrier(2)

    def wrapped(call):
        barrier.wait()
        try:
            return ("ok", call())
        except HTTPException as error:
            return ("error", error.status_code)

    with ThreadPoolExecutor(max_workers=2) as pool:
        return list(pool.map(wrapped, (call_a, call_b)))


def test_two_clients_cannot_take_the_last_slot():
    owner = company()
    first, second = client("a@example.com"), client("b@example.com")
    event = make_event(owner, capacity=1)

    results = _run_two(
        lambda: book(event, first),
        lambda: book(event, second),
    )

    assert sum(1 for status, _ in results if status == "ok") == 1
    assert [value for status, value in results if status == "error"] == [409]
    assert events_repo.get(event["id"])["reserved"] == 1
    assert len(bookings_repo.list_by_event(event["id"])) == 1
    assert len(ledger_repo.list_by_event(event["id"])) == 1
    booking = bookings_repo.list_by_event(event["id"])[0]
    assert len(audit_repo.list_by_entity("BOOKING", booking["id"])) == 1


def test_concurrent_cancellation_releases_capacity_once():
    owner, customer = company(), client()
    event = make_event(owner)
    booking = book(event, customer, 2, "PAREJA")

    results = _run_two(
        lambda: bookings_service.cancel_booking(booking["id"], customer["id"]),
        lambda: bookings_service.cancel_booking(booking["id"], customer["id"]),
    )

    assert sum(1 for status, _ in results if status == "ok") == 1
    assert [value for status, value in results if status == "error"] == [404]
    assert events_repo.get(event["id"])["reserved"] == 0
    ledger = ledger_repo.list_by_event(event["id"])
    assert len([entry for entry in ledger if entry["type"] == "SALE"]) == 1
    assert len([entry for entry in ledger if entry["type"] == "CANCELLATION"]) == 1
    audit = audit_repo.list_by_entity("BOOKING", booking["id"])
    assert len([entry for entry in audit if entry["action"] == "BOOKING_CANCELLED"]) == 1


def test_concurrent_duplicate_email_creates_one_user():
    barrier = threading.Barrier(2)

    def create(name: str):
        barrier.wait()
        try:
            users_service.create_user(
                UserIn(
                    name=name,
                    email="duplicado@example.com",
                    role="CLIENT",
                    country="Colombia",
                    department="Valle",
                    city="Cali",
                )
            )
            return "ok"
        except HTTPException as error:
            return error.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(create, ("Uno", "Dos")))

    assert sorted(results, key=str) == [409, "ok"]
    assert len(users_repo.list_all()) == 1


def test_concurrent_review_creates_one_review():
    owner, customer = company(), client()
    event = make_event(owner, minutes=30)
    booking = book(event, customer, 1)
    bookings_service.mark_attendance(owner["id"], booking["id"])

    barrier = threading.Barrier(2)

    def review() -> str:
        barrier.wait()
        try:
            reviews_service.create_review(
                event["id"],
                ReviewIn(customer_id=customer["id"], stars=5, comment="Bien"),
            )
            return "ok"
        except HTTPException as error:
            return str(error.status_code)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: review(), (0, 1)))

    assert sorted(results) == ["409", "ok"]
    assert len(reviews_repo.list_by_event(event["id"])) == 1


def test_concurrent_favorite_is_idempotent():
    owner, customer = company(), client()
    event = make_event(owner)
    barrier = threading.Barrier(2)

    def favorite() -> str:
        barrier.wait()
        return favorites_service.add_favorite(customer["id"], event["id"])["favorited"] and "ok"

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: favorite(), (0, 1)))

    assert results == ["ok", "ok"]
    assert len(favorites_repo.list_by_customer(customer["id"])) == 1


def test_intermediate_failure_rolls_back_event_booking_and_ledger(monkeypatch):
    owner, customer = company(), client()
    event = make_event(owner)

    def fail_ledger(self, item):
        raise RuntimeError("fallo simulado del ledger")

    monkeypatch.setattr(SqliteTransaction, "put_ledger", fail_ledger)

    with pytest.raises(RuntimeError):
        book(event, customer, 1)

    stored_event = events_repo.get(event["id"])
    assert stored_event["reserved"] == 0
    assert stored_event["version"] == 1
    assert bookings_repo.list_by_event(event["id"]) == []
    assert ledger_repo.list_by_event(event["id"]) == []


def test_optimistic_version_rejects_stale_event_update(tmp_path):
    repos = SqliteRepositories(str(tmp_path / "versions.sqlite3"))
    repos.events.put(
        "event-1",
        {
            "id": "event-1",
            "company_id": "company-1",
            "title": "Versión",
            "category": "Cultura",
            "date": datetime.now(timezone.utc) + timedelta(days=2),
            "city": "Cali",
            "price": 1000,
            "currency": "COP",
            "capacity": 10,
            "reserved": 0,
            "status": "PUBLISHED",
            "created_at": "2026-12-06T00:00:00+00:00",
        },
    )
    first = repos.events.get("event-1")
    second = repos.events.get("event-1")

    with repos.transaction() as tx:
        tx.put_event(first, expected_version=first["version"])

    with pytest.raises(PersistenceConflictError):
        with repos.transaction() as tx:
            tx.put_event(second, expected_version=second["version"])

    current = repos.events.get("event-1")
    assert current["version"] == 2
    repos.close()


def test_two_sqlite_connections_serialize_the_last_slot(tmp_path):
    path = str(tmp_path / "multi-connection.sqlite3")
    first = SqliteRepositories(path)
    first.events.put(
        "event-1",
        {
            "id": "event-1",
            "company_id": "company-1",
            "title": "Cupo único",
            "category": "Cultura",
            "date": datetime.now(timezone.utc) + timedelta(days=2),
            "city": "Cali",
            "price": 1000,
            "currency": "COP",
            "capacity": 1,
            "reserved": 0,
            "status": "PUBLISHED",
            "created_at": "2026-12-06T00:00:00+00:00",
        },
    )
    second = SqliteRepositories(path)
    barrier = threading.Barrier(2)

    def attempt(repos: SqliteRepositories) -> str:
        barrier.wait()
        try:
            with repos.transaction() as tx:
                event = tx.get_event("event-1")
                if event["reserved"] + 1 > event["capacity"]:
                    raise PersistenceConflictError("Cupos insuficientes")
                event["reserved"] += 1
                tx.put_event(
                    event,
                    expected_version=event["version"],
                    reservation_delta=1,
                )
            return "ok"
        except PersistenceConflictError:
            return "conflict"

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt, (first, second)))

    assert sorted(results) == ["conflict", "ok"]
    assert first.events.get("event-1")["reserved"] == 1
    first.close()
    second.close()


class FakeDynamoTable:
    def __init__(self):
        self.operations = []
        self.token = None

    def build_item(self, pk, sk, entity_type, data, gsi1=None, gsi2=None, gsi3=None):
        item = {"pk": pk, "sk": sk, "entity_type": entity_type, "data": data}
        for name, pair in (("gsi1", gsi1), ("gsi2", gsi2), ("gsi3", gsi3)):
            if pair:
                item[f"{name}pk"], item[f"{name}sk"] = pair
        return item

    def transact_write(self, operations, client_request_token):
        self.operations = operations
        self.token = client_request_token


def test_dynamodb_transaction_uses_conditions_and_a_request_token():
    table = FakeDynamoTable()
    transaction = DynamoTransaction(table)
    event = {
        "id": "event-1",
        "company_id": "company-1",
        "title": "Evento",
        "category": "Cultura",
        "date": datetime.now(timezone.utc) + timedelta(days=2),
        "city": "Cali",
        "price": 1000.0,
        "currency": "COP",
        "capacity": 2,
        "reserved": 1,
        "status": "PUBLISHED",
        "created_at": "2026-12-06T00:00:00+00:00",
        "version": 1,
    }
    transaction.put_event(event, expected_version=1, reservation_delta=1)
    operation = transaction._operations[0]["Put"]
    assert "#data.#reserved + :delta <= #data.#capacity" in operation["ConditionExpression"]
    assert operation["ExpressionAttributeValues"][":delta"] == 1
    transaction.commit()
    assert table.operations
    assert table.token

    booking = {
        "id": "booking-1",
        "ticket_code": "ER-TEST",
        "event_id": "event-1",
        "company_id": "company-1",
        "customer_id": "client-1",
        "quantity": 1,
        "kind": "INDIVIDUAL",
        "status": "CONFIRMED",
        "total": 1000.0,
        "created_at": "2026-12-06T00:00:00+00:00",
        "version": 1,
    }
    booking_tx = DynamoTransaction(table)
    booking_tx.put_booking(
        booking,
        expected_version=1,
        expected_status="CONFIRMED",
    )
    booking_op = booking_tx._operations[0]["Put"]
    assert "#data.#status = :expected_status" in booking_op["ConditionExpression"]
    assert booking_op["ExpressionAttributeValues"][":expected_status"] == "CONFIRMED"

    user_tx = DynamoTransaction(table)
    user_tx.put_user(
        {
            "id": "user-1",
            "email": "user@example.com",
            "auth_subject": "subject-1",
            "role": "CLIENT",
            "version": 1,
        },
        expected_version=1,
        previous_email="user@example.com",
        previous_auth_subject="subject-1",
    )
    # Usuario + bloqueo de correo + bloqueo de sujeto.
    assert len(user_tx._operations) == 3
    assert all("Put" in operation for operation in user_tx._operations)
