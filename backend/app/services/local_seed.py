from datetime import timedelta

from app.core.config import settings
from app.core.datetime import utc_now
from app.core.local_auth import LOCAL_IDENTITIES, identity_for_key
from app.repositories import bookings_repo, events_repo, users_repo
from app.schemas.bookings import BookingIn
from app.services import bookings as bookings_service

LOCAL_EVENT_JAZZ_ID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
LOCAL_EVENT_MARKET_ID = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"


def _seed_users() -> None:
    for identity in LOCAL_IDENTITIES:
        if users_repo.get(identity.id):
            continue
        users_repo.put(
            identity.id,
            {
                "id": identity.id,
                "auth_subject": identity.subject,
                "auth_provider": "local",
                "cognito_sub": None,
                "name": identity.name,
                "email": identity.email,
                "role": identity.role,
                "country": identity.country,
                "department": identity.department,
                "city": identity.city,
                "zone": identity.zone,
                "bio": identity.bio,
                "avatar": None,
                "show_activity": True,
                "owner_name": identity.owner_name,
                "tax_id": identity.tax_id,
                "currency": identity.currency,
            },
        )


def _seed_events(company_id: str) -> None:
    now = utc_now()
    events = (
        {
            "id": LOCAL_EVENT_JAZZ_ID,
            "company_id": company_id,
            "title": "Noche de jazz en el centro",
            "category": "Música",
            "date": now + timedelta(days=14, hours=19),
            "city": "Cali",
            "country": "Colombia",
            "department": "Valle del Cauca",
            "price": 85000,
            "currency": "COP",
            "capacity": 80,
            "description": "Un concierto íntimo de jazz para probar reservas, cupos y tiquetes.",
            "image": "/posters/jazz.svg",
            "reserved": 0,
            "status": "PUBLISHED",
            "created_at": now.isoformat(),
        },
        {
            "id": LOCAL_EVENT_MARKET_ID,
            "company_id": company_id,
            "title": "Mercado de sabores",
            "category": "Gastronomía",
            "date": now + timedelta(days=30, hours=11),
            "city": "Cali",
            "country": "Colombia",
            "department": "Valle del Cauca",
            "price": 45000,
            "currency": "COP",
            "capacity": 120,
            "description": "Recorrido de cocinas locales para probar el panel de empresa y sus finanzas.",
            "image": "/posters/mercado.svg",
            "reserved": 0,
            "status": "PUBLISHED",
            "created_at": now.isoformat(),
        },
    )
    for event in events:
        if not events_repo.get(event["id"]):
            events_repo.put(event["id"], event)


def _seed_booking() -> None:
    client = identity_for_key("client")
    if client is None:
        return
    existing = any(
        booking.get("event_id") == LOCAL_EVENT_JAZZ_ID
        for booking in bookings_repo.list_by_customer(client.id)
    )
    if existing:
        return
    event = events_repo.get(LOCAL_EVENT_JAZZ_ID)
    if not event:
        return
    bookings_service.create_booking(
        LOCAL_EVENT_JAZZ_ID,
        BookingIn(customer_id=client.id, quantity=2, kind="PAREJA"),
    )


def seed_local_data(with_resources: bool = True) -> bool:
    """Carga identidades y recursos de desarrollo solo en modo local.

    Es idempotente. No se ejecuta en staging ni producción. Las pruebas pueden
    pedir solo las identidades para construir sus propios recursos.
    """

    if not settings.is_local_development:
        return False

    company = identity_for_key("company")
    if company is None:
        return False

    _seed_users()
    if with_resources:
        _seed_events(company.id)
        _seed_booking()
    return True
