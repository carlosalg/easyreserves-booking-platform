from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError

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
from app.services import profiles as profiles_service
from app.services import recommendations as recommendations_service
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


def local_identity(key: str):
    seed_local_data(with_resources=False)
    identity = identity_for_key(key)
    account = users_repo.get(identity.id) if identity else None
    assert account is not None
    return account


def local_headers(key: str) -> dict[str, str]:
    seed_local_data(with_resources=False)
    api = TestClient(main.app)
    response = api.post("/auth/local/login", json={"identity": key})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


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


def test_event_price_rejects_non_finite_values():
    co = company()
    for value in (float("inf"), float("nan")):
        with pytest.raises(ValidationError):
            make_event(co, price=value)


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
    booking = book(
        make_event(
            co,
            date=datetime.now(timezone.utc) + timedelta(minutes=30),
        ),
        customer,
        1,
    )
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


def test_cors_allows_the_local_frontend():
    api = TestClient(main.app)
    response = api.options(
        "/events",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "Authorization, Idempotency-Key",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "authorization" in response.headers["access-control-allow-headers"].lower()
    assert "idempotency-key" in response.headers["access-control-allow-headers"].lower()


def test_auth_me_hides_private_fields():
    api = TestClient(main.app)
    account = api.get("/auth/me", headers=local_headers("client")).json()
    assert account["email"] == "cliente@local.easyreserves"
    for key in ("address", "document_number", "document_type", "cognito_sub"):
        assert key not in account


def test_account_update_only_changes_allowed_fields():
    customer = local_identity("client")
    api = TestClient(main.app)
    response = api.patch(
        f"/users/{customer['id']}",
        headers=local_headers("client"),
        json={"name": "Cliente Editado", "bio": "Nueva biografía", "role": "COMPANY"},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["name"] == "Cliente Editado"
    assert payload["bio"] == "Nueva biografía"
    assert payload["role"] == "CLIENT"


def test_client_booking_list_and_ticket_include_event_context():
    co, customer = local_identity("company"), local_identity("client")
    event = make_event(co, title="Noche de jazz", city="Cali")
    booking = book(event, customer, 2, "PAREJA")
    api = TestClient(main.app)
    headers = local_headers("client")

    bookings = api.get(f"/clients/{customer['id']}/bookings", headers=headers).json()
    assert len(bookings) == 1
    assert bookings[0]["event"]["title"] == "Noche de jazz"
    assert bookings[0]["company"]["name"] == co["name"]

    ticket = api.get(f"/bookings/{booking['id']}/ticket", headers=headers).json()
    assert ticket["ticket_code"] == booking["ticket_code"]
    assert ticket["event"] == "Noche de jazz"
    assert "document_number" not in str(ticket)


def test_company_booking_list_does_not_return_customer_email():
    co, customer = local_identity("company"), local_identity("client")
    event = make_event(co)
    book(event, customer, 1)
    api = TestClient(main.app)
    bookings = api.get(f"/companies/{co['id']}/bookings", headers=local_headers("company")).json()
    assert bookings[0]["customer"]["name"] == customer["name"]
    assert "email" not in str(bookings)


def test_favorites_can_be_added_listed_and_removed():
    co, customer = local_identity("company"), local_identity("client")
    event = make_event(co)
    api = TestClient(main.app)
    headers = local_headers("client")

    added = api.post(f"/clients/{customer['id']}/favorites/{event['id']}", headers=headers)
    assert added.status_code == 200
    assert added.json()["favorited"] is True

    listed = api.get(f"/clients/{customer['id']}/favorites", headers=headers).json()
    assert [item["id"] for item in listed] == [event["id"]]

    removed = api.delete(f"/clients/{customer['id']}/favorites/{event['id']}", headers=headers)
    assert removed.json()["favorited"] is False
    assert api.get(f"/clients/{customer['id']}/favorites", headers=headers).json() == []


def test_review_requires_completed_attendance_and_is_unique():
    co, customer = local_identity("company"), local_identity("client")
    event = make_event(
        co,
        date=datetime.now(timezone.utc) + timedelta(minutes=30),
    )
    booking = book(event, customer, 1)
    api = TestClient(main.app)
    headers = local_headers("client")

    forbidden = api.post(
        f"/events/{event['id']}/reviews",
        headers=headers,
        json={"customer_id": customer["id"], "stars": 5, "comment": "Excelente"},
    )
    assert forbidden.status_code == 403

    bookings_service.mark_attendance(co["id"], booking["id"])
    created = api.post(
        f"/events/{event['id']}/reviews",
        headers=headers,
        json={"customer_id": customer["id"], "stars": 5, "comment": "Excelente"},
    )
    assert created.status_code == 200
    assert created.json()["customer_name"] == customer["name"]
    assert created.json()["stars"] == 5

    duplicate = api.post(
        f"/events/{event['id']}/reviews",
        headers=headers,
        json={"customer_id": customer["id"], "stars": 4, "comment": "Otra vez"},
    )
    assert duplicate.status_code == 409


def test_finance_summary_includes_sales_expenses_and_net():
    co, customer = local_identity("company"), local_identity("client")
    event = make_event(co, price=100000)
    book(event, customer, 1)
    api = TestClient(main.app)
    company_headers = local_headers("company")

    response = api.post(
        f"/companies/{co['id']}/events/{event['id']}/expenses",
        headers={
            **company_headers,
            "Idempotency-Key": "expense-test-sound-001",
        },
        json={"description": "Sonido", "amount": 25000},
    )
    assert response.status_code == 200

    finance = api.get(f"/companies/{co['id']}/finance", headers=company_headers).json()
    assert finance["summary"]["sales"] == 100000
    assert finance["summary"]["expenses"] == 25000
    assert finance["summary"]["net"] == 75000
    assert finance["events"][0]["net"] == 75000

    forbidden = api.post(
        f"/companies/{customer['id']}/events/{event['id']}/expenses",
        headers={
            **local_headers("client"),
            "Idempotency-Key": "expense-test-forbidden-001",
        },
        json={"description": "No permitido", "amount": 1},
    )
    assert forbidden.status_code == 403


def test_event_detail_returns_company_rating_and_availability():
    co, customer = company(), client()
    event = make_event(co, capacity=10, title="Detalle")
    book(event, customer, 2, "PAREJA")
    api = TestClient(main.app)
    detail = api.get(f"/events/{event['id']}").json()
    assert detail["company_name"] == co["name"]
    assert detail["available"] == 8
    assert detail["rating"] is None
    assert api.get("/events/no-existe").status_code == 404
