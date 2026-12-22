from fastapi import APIRouter, Depends

from app.api.deps import AuthContext, require_client
from app.schemas.reviews import ReviewIn
from app.services import reviews as reviews_service

router = APIRouter(tags=["reviews"])


@router.get("/events/{event_id}/reviews")
def list_reviews(event_id: str) -> list[dict]:
    return reviews_service.list_reviews(event_id)


@router.post("/events/{event_id}/reviews")
def create_review(
    event_id: str,
    data: ReviewIn,
    context: AuthContext = Depends(require_client),
) -> dict:
    # El autor de la reseña sale del token, no del cuerpo.
    payload = data.model_copy(update={"customer_id": context.account["id"]})
    return reviews_service.create_review(event_id, payload)
