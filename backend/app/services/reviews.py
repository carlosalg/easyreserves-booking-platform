from uuid import uuid4

from fastapi import HTTPException

from app.core.datetime import utc_now
from app.repositories import bookings_repo, events_repo, reviews_repo, users_repo
from app.schemas.reviews import ReviewIn


def _view(review: dict) -> dict:
    customer = users_repo.get(review["customer_id"]) or {}
    item = dict(review)
    item["customer_name"] = customer.get("name", "Cliente")
    return item


def list_reviews(event_id: str) -> list[dict]:
    if not events_repo.get(event_id):
        raise HTTPException(status_code=404, detail="Evento no encontrado")
    reviews = reviews_repo.find(lambda review: review["event_id"] == event_id)
    reviews.sort(key=lambda review: review.get("created_at", ""), reverse=True)
    return [_view(review) for review in reviews]


def create_review(event_id: str, data: ReviewIn) -> dict:
    event = events_repo.get(event_id)
    if not event:
        raise HTTPException(status_code=404, detail="Evento no encontrado")

    customer = users_repo.get(data.customer_id)
    if not customer or customer.get("role") != "CLIENT":
        raise HTTPException(status_code=403, detail="Se requiere una cuenta de cliente")

    attended = any(
        booking["customer_id"] == data.customer_id
        and booking["event_id"] == event_id
        and booking["status"] == "COMPLETED"
        for booking in bookings_repo.all()
    )
    if not attended:
        raise HTTPException(
            status_code=403,
            detail="Solo puedes reseñar un evento al que hayas asistido",
        )

    duplicate = reviews_repo.first(
        lambda review: review["event_id"] == event_id
        and review["customer_id"] == data.customer_id
    )
    if duplicate:
        raise HTTPException(status_code=409, detail="Ya reseñaste este evento")

    review = {
        "id": str(uuid4()),
        "event_id": event_id,
        "customer_id": data.customer_id,
        "stars": data.stars,
        "comment": data.comment.strip(),
        "created_at": utc_now().isoformat(),
    }
    reviews_repo.put(review["id"], review)
    return _view(review)
