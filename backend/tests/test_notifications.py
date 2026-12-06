from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

import pytest

from app.core.config import Settings
from app.core.datetime import utc_now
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
from app.repositories.dynamodb import (
    DynamoNotificationRepository,
    DynamoTransaction,
)
from app.repositories.sqlite import SqliteRepositories
from app.schemas.bookings import BookingIn
from app.schemas.events import EventIn
from app.schemas.users import UserIn
from app.services import bookings as bookings_service
from app.services import events as events_service
from app.services import notifications as notification_service
from app.services import users as users_service
from app.services.notification_processor import NotificationProcessor
from app.services.notification_providers import (
    LocalNotificationProvider,
    NotificationPermanentError,
    NotificationTemporaryError,
)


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


def company(email: str = "outbox-company@example.com") -> dict:
    return users_service.create_user(
        UserIn(
            name="Empresa Outbox",
            email=email,
            role="COMPANY",
            country="Colombia",
            department="Valle del Cauca",
            city="Cali",
        )
    )


def client(email: str = "outbox-client@example.com") -> dict:
    return users_service.create_user(
        UserIn(
            name="Cliente Outbox",
            email=email,
            role="CLIENT",
            country="Colombia",
            department="Valle del Cauca",
            city="Cali",
        )
    )


def make_event(owner: dict, *, minutes: int = 30) -> dict:
    starts = datetime.now(timezone.utc) + timedelta(minutes=minutes)
    return events_service.create_event(
        EventIn(
            company_id=owner["id"],
            title="Evento Outbox",
            category="Cultura",
            starts_at=starts,
            ends_at=starts + timedelta(hours=2),
            timezone="America/Bogota",
            city="Cali",
            price=100000,
            currency="COP",
            capacity=10,
        )
    )


def book(event: dict, customer: dict) -> dict:
    return bookings_service.create_booking(
        event["id"],
        BookingIn(customer_id=customer["id"], quantity=1),
    )


def notification_record(
    *,
    notification_id: str = "notification-1",
    status: str = "PENDING",
    attempts: int = 0,
    max_attempts: int = 5,
    next_attempt_at: str | None = None,
    lease_expires_at: str | None = None,
    owner_id: str = "customer-1",
    deduplication_key: str | None = None,
) -> dict:
    now = utc_now().isoformat()
    return {
        "id": notification_id,
        "version": 1,
        "reference_type": "BOOKING",
        "reference_id": "booking-1",
        "owner_id": owner_id,
        "type": "booking.confirmed",
        "channel": "EMAIL",
        "recipient_email": "customer@example.com",
        "payload": {"subject": "Reserva", "body": "Confirmada"},
        "status": status,
        "attempts": attempts,
        "max_attempts": max_attempts,
        "next_attempt_at": next_attempt_at or now,
        "lease_expires_at": lease_expires_at,
        "created_at": now,
        "updated_at": now,
        "sent_at": None,
        "last_error": None,
        "deduplication_key": deduplication_key or f"dedup:{notification_id}",
        "provider_message_id": None,
    }


def put_notification(record: dict) -> dict:
    with repositories.transaction() as tx:
        return tx.put_notification(record)


def owner_notifications(owner_id: str) -> list[dict]:
    return repositories.notifications.list_for_owner(owner_id, 100)


def test_booking_creates_notification_in_same_database():
    owner, customer = company(), client()
    event = make_event(owner)
    booking = book(event, customer)

    notifications = owner_notifications(customer["id"])
    confirmation = next(
        item for item in notifications if item["type"] == "booking.confirmed"
    )
    assert confirmation["status"] == "PENDING"
    assert confirmation["reference_id"] == booking["id"]
    assert confirmation["payload"]["ticket_code"] == booking["ticket_code"]
    assert confirmation["payload"]["event_title"] == event["title"]
    assert confirmation["attempts"] == 0


def test_cancellation_and_attendance_notifications_are_created():
    owner, customer = company(), client()
    event = make_event(owner, minutes=60 * 24 * 10)
    booking = book(event, customer)
    bookings_service.cancel_booking(
        booking["id"],
        customer["id"],
        "outbox-cancel-0001",
        "Cambio de planes",
    )

    cancelled = next(
        item
        for item in owner_notifications(customer["id"])
        if item["type"] == "booking.cancelled"
    )
    assert cancelled["payload"]["reason"] == "Cambio de planes"
    assert cancelled["status"] == "PENDING"

    event2 = make_event(owner, minutes=30)
    booking2 = book(event2, customer)
    bookings_service.mark_attendance(
        owner["id"],
        booking2["id"],
        "outbox-attendance-0001",
    )
    attended = next(
        item
        for item in owner_notifications(customer["id"])
        if item["type"] == "booking.attendance_confirmed"
    )
    assert attended["payload"]["attended_at"] is not None


def test_event_creation_notifies_owner_company():
    owner = company()
    event = make_event(owner)

    notifications = owner_notifications(owner["id"])
    published = next(
        item for item in notifications if item["type"] == "event.published"
    )
    assert published["reference_id"] == event["id"]
    assert published["status"] == "PENDING"


def test_missing_recipient_is_explicit_and_not_retried():
    owner = company()
    customer = client()
    users_repo.put(customer["id"], {**customer, "email": ""})
    event = make_event(owner)
    book(event, customer)

    confirmation = next(
        item
        for item in owner_notifications(customer["id"])
        if item["type"] == "booking.confirmed"
    )
    assert confirmation["status"] == "FAILED"
    assert confirmation["recipient_email"] is None
    assert confirmation["attempts"] == 0
    assert "correo" in confirmation["last_error"].lower()


def test_booking_rollback_removes_notification(monkeypatch):
    owner, customer = company(), client()
    event = make_event(owner)

    def fail(*args, **kwargs):
        del args, kwargs
        raise RuntimeError("fallo de prueba")

    monkeypatch.setattr(notification_service, "booking_confirmed", fail)

    with pytest.raises(RuntimeError):
        book(event, customer)

    assert bookings_repo.list_by_customer(customer["id"]) == []
    assert [
        item
        for item in owner_notifications(customer["id"])
        if item["type"] == "booking.confirmed"
    ] == []


def test_deduplication_keeps_one_notification():
    owner, customer = company(), client()
    event = make_event(owner)
    booking = book(event, customer)
    stored_booking = bookings_repo.get(booking["id"])
    stored_event = events_repo.get(event["id"])
    assert stored_booking and stored_event

    with repositories.transaction() as tx:
        notification_service.booking_confirmed(
            tx,
            stored_booking,
            customer,
            stored_event,
        )

    confirmations = [
        item
        for item in owner_notifications(customer["id"])
        if item["type"] == "booking.confirmed"
    ]
    assert len(confirmations) == 1


def test_notification_survives_sqlite_restart(tmp_path):
    path = tmp_path / "notifications.sqlite3"
    first = SqliteRepositories(str(path))
    record = notification_record(notification_id="restart-1")
    with first.transaction() as tx:
        tx.put_notification(record)
    first.close()

    reopened = SqliteRepositories(str(path))
    persisted = reopened.notifications.get("restart-1")
    reopened.close()

    assert persisted is not None
    assert persisted["status"] == "PENDING"
    assert persisted["payload"]["subject"] == "Reserva"


def test_abandoned_processing_is_reclaimed():
    record = notification_record(
        notification_id="abandoned-1",
        status="PROCESSING",
        attempts=1,
        lease_expires_at="2000-01-01T00:00:00+00:00",
    )
    put_notification(record)
    now = utc_now().isoformat()

    due = repositories.notifications.list_due(now, 10)
    assert [item["id"] for item in due] == ["abandoned-1"]

    claimed = repositories.notifications.claim(
        "abandoned-1",
        now,
        (utc_now() + timedelta(minutes=5)).isoformat(),
    )
    assert claimed is not None
    assert claimed["status"] == "PROCESSING"
    assert claimed["attempts"] == 2


def test_two_claims_only_one_wins():
    put_notification(notification_record(notification_id="claim-1"))
    now = utc_now().isoformat()
    lease = (utc_now() + timedelta(minutes=5)).isoformat()

    first = repositories.notifications.claim("claim-1", now, lease)
    second = repositories.notifications.claim("claim-1", now, lease)

    assert first is not None
    assert second is None


def test_processor_marks_delivery_sent():
    put_notification(notification_record(notification_id="sent-1"))
    processor = NotificationProcessor(
        repositories.notifications,
        LocalNotificationProvider(),
        Settings(notification_max_attempts=5),
    )

    stats = processor.process_batch()

    assert stats.sent == 1
    stored = repositories.notifications.get("sent-1")
    assert stored["status"] == "SENT"
    assert stored["sent_at"] is not None
    assert stored["provider_message_id"].startswith("local:")


def test_temporary_failure_schedules_retry():
    put_notification(notification_record(notification_id="retry-1"))

    class TemporaryProvider:
        def send(self, notification):
            del notification
            raise NotificationTemporaryError("proveedor temporal")

    processor = NotificationProcessor(
        repositories.notifications,
        TemporaryProvider(),
        Settings(
            notification_max_attempts=5,
            notification_retry_base_seconds=1,
            notification_retry_max_seconds=10,
        ),
    )

    stats = processor.process_batch()
    stored = repositories.notifications.get("retry-1")

    assert stats.retried == 1
    assert stored["status"] == "RETRY"
    assert stored["attempts"] == 1
    assert stored["next_attempt_at"] > utc_now().isoformat()


def test_permanent_failure_is_not_retried():
    put_notification(notification_record(notification_id="permanent-1"))

    class PermanentProvider:
        def send(self, notification):
            del notification
            raise NotificationPermanentError("rechazo definitivo")

    processor = NotificationProcessor(
        repositories.notifications,
        PermanentProvider(),
        Settings(notification_max_attempts=5),
    )

    stats = processor.process_batch()
    stored = repositories.notifications.get("permanent-1")

    assert stats.failed == 1
    assert stored["status"] == "FAILED"
    assert stored["attempts"] == 1
    assert stored["last_error"] == "rechazo definitivo"


def test_max_attempts_moves_to_failed():
    put_notification(
        notification_record(
            notification_id="max-1",
            max_attempts=1,
        )
    )

    class TemporaryProvider:
        def send(self, notification):
            del notification
            raise NotificationTemporaryError("temporal")

    processor = NotificationProcessor(
        repositories.notifications,
        TemporaryProvider(),
        Settings(
            notification_max_attempts=1,
            notification_retry_base_seconds=1,
            notification_retry_max_seconds=10,
        ),
    )

    stats = processor.process_batch()
    stored = repositories.notifications.get("max-1")

    assert stats.failed == 1
    assert stored["status"] == "FAILED"
    assert stored["attempts"] == 1


def test_backoff_is_exponential_and_capped(monkeypatch):
    monkeypatch.setattr("app.services.notification_processor.random.uniform", lambda a, b: 1.0)
    processor = NotificationProcessor(
        repositories.notifications,
        LocalNotificationProvider(),
        Settings(
            notification_retry_base_seconds=2,
            notification_retry_max_seconds=10,
        ),
    )

    assert processor.retry_delay_seconds(1) == 2
    assert processor.retry_delay_seconds(2) == 4
    assert processor.retry_delay_seconds(10) == 10


def test_owner_isolation():
    put_notification(
        notification_record(
            notification_id="owner-a",
            owner_id="owner-a",
        )
    )
    put_notification(
        notification_record(
            notification_id="owner-b",
            owner_id="owner-b",
            deduplication_key="dedup:owner-b",
        )
    )

    records = owner_notifications("owner-a")
    assert [record["id"] for record in records] == ["owner-a"]


def test_dynamo_transaction_buffers_notification_insert():
    table = MagicMock()
    table.build_item.return_value = {"pk": "NOTIFICATION#tx-1"}
    transaction = DynamoTransaction(table)

    transaction.put_notification(
        notification_record(notification_id="tx-1")
    )

    assert len(transaction._operations) == 1
    put = transaction._operations[0]["Put"]
    assert put["Item"]["pk"] == "NOTIFICATION#tx-1"


def test_dynamo_claim_uses_version_and_status_condition():
    table = MagicMock()
    table.get.return_value = notification_record(notification_id="dynamo-1")
    table.build_item.return_value = {"pk": "NOTIFICATION#dynamo-1"}
    table.put_conditional.return_value = {"id": "dynamo-1"}
    repository = DynamoNotificationRepository(table)

    claimed = repository.claim(
        "dynamo-1",
        utc_now().isoformat(),
        (utc_now() + timedelta(minutes=5)).isoformat(),
    )

    assert claimed is not None
    args, kwargs = table.put_conditional.call_args
    del kwargs
    assert "version" in args[1]
    assert args[3][":status"] == "PENDING"
