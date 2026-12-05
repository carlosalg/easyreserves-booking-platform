from uuid import uuid4

from fastapi import HTTPException

from app.core.datetime import as_utc, utc_now
from app.repositories import events_repo, reviews_repo, users_repo
from app.schemas.events import EventIn


def event_view(event: dict) -> dict:
    """Añade datos derivados que el frontend necesita para pintar una ficha.

    No se guardan en el evento: la calificación y la disponibilidad se calculan
    con los repositorios actuales para que sigan siendo correctas al cambiar.
    """

    view = dict(event)
    company = users_repo.get(event.get("company_id", "")) or {}
    reviews = reviews_repo.find(lambda review: review["event_id"] == event["id"])
    total = sum(review["stars"] for review in reviews)
    view["company_name"] = company.get("name")
    view["reviews_count"] = len(reviews)
    view["rating"] = round(total / len(reviews), 2) if reviews else None
    view["available"] = max(0, event["capacity"] - event["reserved"])
    return view


def create_event(data: EventIn) -> dict:
    owner = users_repo.get(data.company_id)
    if not owner or owner["role"] != "COMPANY":
        raise HTTPException(status_code=403, detail="Se requiere una cuenta de empresa")
    if as_utc(data.date) <= utc_now():
        raise HTTPException(status_code=422, detail="La fecha y hora del evento deben ser futuras")
    item = data.model_dump()
    item["date"] = as_utc(data.date)
    item.update(
        id=str(uuid4()),
        reserved=0,
        status="PUBLISHED",
        created_at=utc_now().isoformat(),
    )
    events_repo.put(item["id"], item)
    return event_view(item)


def list_events() -> list[dict]:
    events = events_repo.all()
    events.sort(key=lambda event: event["date"])
    return [event_view(event) for event in events]


def get_event(event_id: str) -> dict:
    event = events_repo.get(event_id)
    if not event:
        raise HTTPException(status_code=404, detail="Evento no encontrado")
    return event_view(event)
