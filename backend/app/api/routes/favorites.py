from fastapi import APIRouter

from app.services import favorites as favorites_service

router = APIRouter(tags=["favorites"])


@router.get("/clients/{customer_id}/favorites")
def list_favorites(customer_id: str) -> list[dict]:
    return favorites_service.list_favorites(customer_id)


@router.post("/clients/{customer_id}/favorites/{event_id}")
def add_favorite(customer_id: str, event_id: str) -> dict:
    return favorites_service.add_favorite(customer_id, event_id)


@router.delete("/clients/{customer_id}/favorites/{event_id}")
def remove_favorite(customer_id: str, event_id: str) -> dict:
    return favorites_service.remove_favorite(customer_id, event_id)
