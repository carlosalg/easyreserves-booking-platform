from fastapi import APIRouter

from app.services import recommendations as recommendations_service

router = APIRouter(tags=["recommendations"])


@router.get("/clients/{customer_id}/recommendations")
def recommendations(customer_id: str) -> list[dict]:
    return recommendations_service.recommendations(customer_id)
