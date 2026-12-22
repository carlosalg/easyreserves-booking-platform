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
from app.repositories.dynamodb import _from_dynamo, _to_dynamo
from app.repositories.sqlite import SqliteRepositories
from app.schemas.events import EventIn
from app.schemas.users import UserIn
from app.services import events as events_service
from app.services import policies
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


def company(email: str = "temporal@example.com") -> dict:
    return users_service.create_user(
        UserIn(
            name="Empresa temporal",
            email=email,
            role="COMPANY",
            country="Colombia",
            department="Valle del Cauca",
            city="Cali",
        )
    )


def make_event(
    owner: dict,
    *,
    starts_at: datetime | None = None,
    ends_at: datetime | None = None,
    timezone_name: str = "America/Bogota",
) -> dict:
    return events_service.create_event(
        EventIn(
            company_id=owner["id"],
            title="Evento temporal",
            category="Cultura",
            starts_at=starts_at or (datetime.now(timezone.utc) + timedelta(days=10)),
            ends_at=ends_at
            or (
                (starts_at or (datetime.now(timezone.utc) + timedelta(days=10)))
                + timedelta(hours=2)
            ),
            timezone=timezone_name,
            city="Cali",
            price=100000,
            currency="COP",
            capacity=10,
        )
    )


def make_legacy_event(owner: dict) -> dict:
    return events_service.create_event(
        EventIn(
            company_id=owner["id"],
            title="Evento antiguo",
            category="Cultura",
            date=datetime.now(timezone.utc) + timedelta(days=10),
            city="Cali",
            price=100000,
            currency="COP",
            capacity=10,
        )
    )


def test_event_requires_ends_at_for_new_temporal_contract():
    owner = company()

    with pytest.raises(HTTPException) as error:
        events_service.create_event(
            EventIn(
                company_id=owner["id"],
                title="Sin fin",
                category="Cultura",
                starts_at=datetime.now(timezone.utc) + timedelta(days=1),
                timezone="America/Bogota",
                city="Cali",
                price=1,
                currency="COP",
                capacity=1,
            )
        )

    assert error.value.status_code == 422


def test_event_requires_timezone_for_new_temporal_contract():
    owner = company()
    starts = datetime.now(timezone.utc) + timedelta(days=1)

    with pytest.raises(HTTPException) as error:
        events_service.create_event(
            EventIn(
                company_id=owner["id"],
                title="Sin zona",
                category="Cultura",
                starts_at=starts,
                ends_at=starts + timedelta(hours=2),
                city="Cali",
                price=1,
                currency="COP",
                capacity=1,
            )
        )

    assert error.value.status_code == 422


def test_ends_at_must_be_after_starts_at():
    owner = company()
    starts = datetime.now(timezone.utc) + timedelta(days=1)

    for ends in (starts, starts - timedelta(minutes=1)):
        with pytest.raises(HTTPException) as error:
            events_service.create_event(
                EventIn(
                    company_id=owner["id"],
                    title="Fin inválido",
                    category="Cultura",
                    starts_at=starts,
                    ends_at=ends,
                    timezone="America/Bogota",
                    city="Cali",
                    price=1,
                    currency="COP",
                    capacity=1,
                )
            )
        assert error.value.status_code == 422


def test_invalid_iana_timezone_is_rejected():
    owner = company()
    starts = datetime.now(timezone.utc) + timedelta(days=1)

    with pytest.raises(HTTPException) as error:
        events_service.create_event(
            EventIn(
                company_id=owner["id"],
                title="Zona inválida",
                category="Cultura",
                starts_at=starts,
                ends_at=starts + timedelta(hours=2),
                timezone="Marte/Olympus",
                city="Cali",
                price=1,
                currency="COP",
                capacity=1,
            )
        )

    assert error.value.status_code == 422


def test_local_wall_time_is_converted_to_utc_and_preserves_timezone():
    owner = company()
    event = events_service.create_event(
        EventIn(
            company_id=owner["id"],
            title="Hora local",
            category="Cultura",
            starts_at=datetime(2027, 1, 15, 20, 0),
            ends_at=datetime(2027, 1, 15, 22, 0),
            timezone="America/Bogota",
            city="Cali",
            price=1,
            currency="COP",
            capacity=1,
        )
    )

    assert event["starts_at"] == "2027-01-16T01:00:00+00:00"
    assert event["ends_at"] == "2027-01-16T03:00:00+00:00"
    assert event["timezone"] == "America/Bogota"
    assert event["date"].tzinfo is not None


def test_aware_instant_is_preserved_as_utc():
    owner = company()
    starts = datetime(2027, 1, 15, 20, 0, tzinfo=timezone.utc)
    event = events_service.create_event(
        EventIn(
            company_id=owner["id"],
            title="Instante",
            category="Cultura",
            starts_at=starts,
            ends_at=starts + timedelta(hours=2),
            timezone="Europe/Madrid",
            city="Cali",
            price=1,
            currency="COP",
            capacity=1,
        )
    )

    assert event["starts_at"] == "2027-01-15T20:00:00+00:00"
    assert event["ends_at"] == "2027-01-15T22:00:00+00:00"
    assert event["timezone"] == "Europe/Madrid"


def test_nonexistent_local_time_is_rejected():
    owner = company()

    with pytest.raises(HTTPException) as error:
        events_service.create_event(
            EventIn(
                company_id=owner["id"],
                title="Hora inexistente",
                category="Cultura",
                starts_at=datetime(2027, 3, 14, 2, 30),
                ends_at=datetime(2027, 3, 14, 5, 0),
                timezone="America/New_York",
                city="Cali",
                price=1,
                currency="COP",
                capacity=1,
            )
        )

    assert error.value.status_code == 422


def test_ambiguous_local_time_is_rejected():
    owner = company()

    with pytest.raises(HTTPException) as error:
        events_service.create_event(
            EventIn(
                company_id=owner["id"],
                title="Hora ambigua",
                category="Cultura",
                starts_at=datetime(2027, 11, 7, 1, 30),
                ends_at=datetime(2027, 11, 7, 4, 0),
                timezone="America/New_York",
                city="Cali",
                price=1,
                currency="COP",
                capacity=1,
            )
        )

    assert error.value.status_code == 422


def test_legacy_event_has_no_invented_end_or_timezone():
    owner = company()
    event = make_legacy_event(owner)

    assert event["starts_at"]
    assert event["ends_at"] is None
    assert event["timezone"] is None
    assert event["is_finished"] is False
    assert event["attendance_closes_at"] is None


def test_event_in_progress_and_finished_use_real_ends_at(monkeypatch):
    owner = company()
    starts = datetime.now(timezone.utc) + timedelta(minutes=30)
    event = make_event(
        owner,
        starts_at=starts,
        ends_at=starts + timedelta(hours=2),
    )

    during = starts + timedelta(hours=1)
    monkeypatch.setattr(policies, "utc_now", lambda: during)
    assert policies.event_is_started(event) is True
    assert policies.event_is_finished(event) is False

    after = starts + timedelta(hours=3)
    monkeypatch.setattr(policies, "utc_now", lambda: after)
    assert policies.event_is_finished(event) is True
    allowed, reason = policies.can_attend(event, {"status": "CONFIRMED"})
    assert allowed is False
    assert "terminó" in reason


def test_attendance_at_ends_at_is_allowed_and_after_is_rejected(monkeypatch):
    owner = company()
    starts = datetime.now(timezone.utc) + timedelta(minutes=30)
    ends = starts + timedelta(hours=2)
    event = make_event(owner, starts_at=starts, ends_at=ends)

    monkeypatch.setattr(policies, "utc_now", lambda: ends)
    allowed, _ = policies.can_attend(event, {"status": "CONFIRMED"})
    assert allowed is True

    after = ends + timedelta(seconds=1)
    monkeypatch.setattr(policies, "utc_now", lambda: after)
    allowed, _ = policies.can_attend(event, {"status": "CONFIRMED"})
    assert allowed is False


def test_legacy_event_still_opens_attendance_without_inventing_close(monkeypatch):
    owner = company()
    event = make_legacy_event(owner)
    starts = policies.event_start(event)

    monkeypatch.setattr(policies, "utc_now", lambda: starts + timedelta(days=2))
    allowed, _ = policies.can_attend(event, {"status": "CONFIRMED"})
    assert allowed is True
    assert policies.event_is_finished(event) is False


def test_sqlite_migration_preserves_legacy_event_and_adds_temporal_fields(tmp_path):
    path = tmp_path / "legacy.sqlite3"
    repositories = SqliteRepositories(str(path))
    legacy = {
        "id": "old-event",
        "version": 1,
        "company_id": "company-1",
        "title": "Evento persistido",
        "category": "Cultura",
        "date": "2027-01-15T20:00:00",
        "city": "Cali",
        "price": 100000.0,
        "currency": "COP",
        "capacity": 10,
        "description": "",
        "image": None,
        "reserved": 0,
        "status": "PUBLISHED",
        "created_at": "2026-01-01T00:00:00+00:00",
    }
    repositories.events.put("old-event", legacy)
    repositories.close()

    reopened = SqliteRepositories(str(path))
    migrated = reopened.events.get("old-event")
    reopened.close()

    assert migrated is not None
    assert migrated["title"] == "Evento persistido"
    assert migrated["starts_at"] == "2027-01-15T20:00:00+00:00"
    assert migrated["date"] == "2027-01-15T20:00:00+00:00"
    assert migrated["ends_at"] is None
    assert migrated["timezone"] is None
    assert migrated["version"] > legacy["version"]


def test_new_temporal_fields_survive_dynamo_serialization():
    payload = {
        "starts_at": "2027-01-16T01:00:00+00:00",
        "ends_at": "2027-01-16T03:00:00+00:00",
        "timezone": "America/Bogota",
    }

    assert _from_dynamo(_to_dynamo(payload)) == payload


def test_legacy_dynamo_shape_is_compatible_with_event_view():
    legacy = {
        "id": "dynamo-old",
        "company_id": "company-1",
        "title": "Evento Dynamo antiguo",
        "category": "Cultura",
        "date": "2027-01-15T20:00:00+00:00",
        "city": "Cali",
        "price": 100000,
        "currency": "COP",
        "capacity": 10,
        "description": "",
        "image": None,
        "reserved": 0,
        "status": "PUBLISHED",
        "created_at": "2026-01-01T00:00:00+00:00",
    }

    view = events_service.event_view(legacy)
    assert view["ends_at"] is None
    assert view["timezone"] is None
    assert view["is_finished"] is False
    assert view["attendance_closes_at"] is None
