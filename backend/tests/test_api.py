from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException

from app import main
from app.repositories import bookings_repo, events_repo, ledger_repo, users_repo
from app.schemas.bookings import BookingIn
from app.schemas.events import EventIn
from app.schemas.users import UserIn
from app.services import bookings as bookings_service
from app.services import events as events_service
from app.services import profiles as profiles_service
from app.services import recommendations as recommendations_service
from app.services import users as users_service


@pytest.fixture(autouse=True)
def reset_state():
    users_repo.clear()
    events_repo.clear()
    bookings_repo.clear()
    ledger_repo.clear()


def company():
    return users_service.create_user(UserIn(
        name="Empresa Demo", email="empresa@example.com", role="COMPANY",
        country="Colombia", department="Valle del Cauca", city="Buenaventura",
        owner_name="Propietario Demo", tax_id="900123456-7", currency="COP"
    ))


def client():
    return users_service.create_user(UserIn(
        name="Cliente Demo", email="cliente@example.com", role="CLIENT",
        country="Colombia", department="Valle del Cauca", city="Buenaventura",
        currency="COP"
    ))


def test_company_registration_preserves_owner_tax_id_and_currency():
    saved = company()
    assert saved["owner_name"] == "Propietario Demo"
    assert saved["tax_id"] == "900123456-7"
    assert saved["currency"] == "COP"


def test_duplicate_email_is_rejected_case_insensitively():
    company()
    with pytest.raises(HTTPException) as error:
        users_service.create_user(UserIn(
            name="Otra cuenta", email="EMPRESA@example.com", role="CLIENT",
            country="Colombia", department="Valle", city="Cali"
        ))
    assert error.value.status_code == 409


def test_event_booking_applies_family_discount_and_records_currency():
    co = company()
    customer = client()
    event = events_service.create_event(EventIn(
        company_id=co["id"], title="Concierto Demo", category="Música",
        date=datetime.now(timezone.utc) + timedelta(days=10),
        city="Buenaventura", country="Colombia", department="Valle del Cauca",
        price=100000, currency="COP", capacity=100
    ))
    booking = bookings_service.create_booking(event["id"], BookingIn(
        customer_id=customer["id"], quantity=3, kind="FAMILIAR"
    ))
    assert booking["discount_percent"] == 10
    assert booking["total"] == 270000
    assert ledger_repo.all()[0]["currency"] == "COP"


def test_couple_plan_requires_exactly_two_participants():
    co = company()
    customer = client()
    event = events_service.create_event(EventIn(
        company_id=co["id"], title="Evento Demo", category="Cultura",
        date=datetime.now(timezone.utc) + timedelta(days=10),
        city="Buenaventura", price=50000, currency="COP", capacity=100
    ))
    with pytest.raises(HTTPException) as error:
        bookings_service.create_booking(event["id"], BookingIn(
            customer_id=customer["id"], quantity=3, kind="PAREJA"
        ))
    assert error.value.status_code == 422


def make_event(co, **overrides):
    data = dict(company_id=co["id"], title="Evento", category="Cultura",
                date=datetime.now(timezone.utc) + timedelta(days=10),
                city="Buenaventura", price=100000, currency="COP", capacity=100)
    data.update(overrides)
    return events_service.create_event(EventIn(**data))


def book(event, customer, quantity=1, kind="INDIVIDUAL"):
    return bookings_service.create_booking(event["id"], BookingIn(
        customer_id=customer["id"], quantity=quantity, kind=kind))


def test_event_with_past_date_is_rejected():
    co = company()
    with pytest.raises(HTTPException) as error:
        make_event(co, date=datetime.now(timezone.utc) - timedelta(days=1))
    assert error.value.status_code == 422


def test_event_with_naive_future_date_is_stored_as_utc():
    co = company()
    event = make_event(co, date=(datetime.now(timezone.utc) + timedelta(days=5)).replace(tzinfo=None))
    assert event["date"].tzinfo is not None


def test_only_companies_can_create_events():
    customer = client()
    with pytest.raises(HTTPException) as error:
        make_event(customer)
    assert error.value.status_code == 403


def test_booking_cannot_exceed_remaining_capacity():
    co, customer = company(), client()
    event = make_event(co, capacity=5)
    book(event, customer, 4)
    with pytest.raises(HTTPException) as error:
        book(event, customer, 2)
    assert error.value.status_code == 409


def test_school_plan_requires_twenty_participants_and_applies_20_percent():
    co, customer = company(), client()
    event = make_event(co, price=50000)
    with pytest.raises(HTTPException) as error:
        book(event, customer, 10, "ESCOLAR")
    assert error.value.status_code == 422
    booking = book(event, customer, 20, "ESCOLAR")
    assert booking["total"] == 800000


def test_couple_plan_discount_is_five_percent():
    co, customer = company(), client()
    event = make_event(co, price=100000)
    assert book(event, customer, 2, "PAREJA")["total"] == 190000


def test_cancellation_frees_capacity_and_records_ledger_entry():
    co, customer = company(), client()
    event = make_event(co)
    booking = book(event, customer, 3, "FAMILIAR")
    assert events_repo.get(event["id"])["reserved"] == 3
    bookings_service.cancel_booking(booking["id"], customer["id"])
    assert events_repo.get(event["id"])["reserved"] == 0
    assert any(t["type"] == "CANCELLATION" for t in ledger_repo.all())


def test_cancellation_by_another_customer_is_forbidden():
    co, customer = company(), client()
    other = users_service.create_user(UserIn(
        name="Otro", email="otro@example.com", role="CLIENT",
        country="Colombia", department="Valle", city="Cali"))
    booking = book(make_event(co), customer, 1)
    with pytest.raises(HTTPException) as error:
        bookings_service.cancel_booking(booking["id"], other["id"])
    assert error.value.status_code == 403


def test_cancelling_twice_does_not_release_capacity_twice():
    co, customer = company(), client()
    event = make_event(co)
    booking = book(event, customer, 2)
    bookings_service.cancel_booking(booking["id"], customer["id"])
    with pytest.raises(HTTPException) as error:
        bookings_service.cancel_booking(booking["id"], customer["id"])
    assert error.value.status_code == 404
    assert events_repo.get(event["id"])["reserved"] == 0


def test_attendance_only_by_the_organizing_company():
    co, customer = company(), client()
    booking = book(make_event(co), customer, 1)
    other_co = users_service.create_user(UserIn(
        name="Otra Empresa", email="otra@example.com", role="COMPANY",
        country="Colombia", department="Valle", city="Cali"))
    with pytest.raises(HTTPException) as error:
        bookings_service.mark_attendance(other_co["id"], booking["id"])
    assert error.value.status_code == 404
    assert bookings_service.mark_attendance(co["id"], booking["id"])["status"] == "COMPLETED"


def test_ticket_does_not_expose_personal_document():
    co = company()
    customer = users_service.create_user(UserIn(
        name="Con Documento", email="doc@example.com", role="CLIENT",
        country="Colombia", department="Valle", city="Cali", document_number="123456789"))
    booking = book(make_event(co), customer, 1)
    ticket = bookings_service.get_ticket(booking["id"])
    assert "123456789" not in str(ticket)
    assert ticket["ticket_code"].startswith("ER-")


def test_public_profile_hides_private_fields():
    saved = users_service.create_user(UserIn(
        name="Privado", email="privado@example.com", role="CLIENT",
        country="Colombia", department="Valle", city="Cali",
        document_number="999", address="Calle 1"))
    profile = profiles_service.public_profile(saved["id"])
    for key in ("email", "document_number", "address"):
        assert key not in profile


def test_recommendations_prefer_known_categories_and_skip_booked_events():
    co, customer = company(), client()
    booked = make_event(co, title="Ya reservado", category="Música")
    book(booked, customer, 1)
    music = make_event(co, title="Otro concierto", category="Música")
    make_event(co, title="Taller", category="Educación", city="Cali")
    recs = recommendations_service.recommendations(customer["id"])
    titles = [r["event"]["title"] for r in recs]
    assert "Ya reservado" not in titles
    assert titles[0] == "Otro concierto"
    assert music["id"] in [r["event"]["id"] for r in recs]


def test_lambda_handler_is_exposed_when_mangum_is_installed():
    pytest.importorskip("mangum")
    assert callable(main.handler)
