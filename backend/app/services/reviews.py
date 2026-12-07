from uuid import uuid4

from fastapi import HTTPException

from app.core.datetime import utc_now
from app.repositories import events_repo, repositories, reviews_repo, users_repo
from app.repositories.base import PersistenceBusyError, PersistenceConflictError
from app.schemas.reviews import ReviewIn


def _view(review: dict) -> dict:
    customer = users_repo.get(review["customer_id"]) or {}
    item = dict(review)
    item.pop("version", None)
    item["customer_name"] = customer.get("name", "Cliente")
    return item


def list_reviews(event_id: str) -> list[dict]:
    if not events_repo.get(event_id):
        raise HTTPException(status_code=404, detail="Evento no encontrado")
    reviews = reviews_repo.list_by_event(event_id)
    reviews.sort(key=lambda review: review.get("created_at", ""), reverse=True)
    return [_view(review) for review in reviews]


def create_review(event_id: str, data: ReviewIn) -> dict:
    if not data.customer_id:
        raise HTTPException(status_code=422, detail="El cliente es obligatorio")
    try:
        with repositories.transaction() as tx:
            event = tx.get_event(event_id)
            if not event:
                raise HTTPException(status_code=404, detail="Evento no encontrado")

            customer = tx.get_user(data.customer_id)
            if not customer or customer.get("role") != "CLIENT":
                raise HTTPException(
                    status_code=403,
                    detail="Se requiere una cuenta de cliente",
                )

            attended = any(
                booking["customer_id"] == data.customer_id
                and booking["event_id"] == event_id
                and booking["status"] == "COMPLETED"
                for booking in tx.list_bookings_by_customer(data.customer_id)
            )
            if not attended:
                raise HTTPException(
                    status_code=403,
                    detail="Solo puedes reseñar un evento al que hayas asistido",
                )

            if tx.get_review(data.customer_id, event_id):
                raise HTTPException(
                    status_code=409,
                    detail="Ya reseñaste este evento",
                )

            review = {
                "id": str(uuid4()),
                "event_id": event_id,
                "customer_id": data.customer_id,
                "stars": data.stars,
                "comment": data.comment.strip(),
                "created_at": utc_now().isoformat(),
            }
            review = tx.put_review(review)
            tx.record_audit(
                "REVIEW",
                review["id"],
                "REVIEW_CREATED",
                data.customer_id,
                {"event_id": event_id, "stars": data.stars},
            )
            return _view(review)
    except PersistenceConflictError as error:
        raise HTTPException(
            status_code=409,
            detail="Ya reseñaste este evento.",
        ) from error
    except PersistenceBusyError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
