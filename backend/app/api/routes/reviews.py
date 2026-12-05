from fastapi import APIRouter

from app.schemas.reviews import ReviewIn
from app.services import reviews as reviews_service

router = APIRouter(tags=["reviews"])


@router.get("/events/{event_id}/reviews")
def list_reviews(event_id: str) -> list[dict]:
    return reviews_service.list_reviews(event_id)


@router.post("/events/{event_id}/reviews")
def create_review(event_id: str, data: ReviewIn) -> dict:
    return reviews_service.create_review(event_id, data)
