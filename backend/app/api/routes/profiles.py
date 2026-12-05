from fastapi import APIRouter

from app.services import profiles as profiles_service

router = APIRouter(tags=["profiles"])


@router.get("/profiles/{user_id}")
def public_profile(user_id: str) -> dict:
    return profiles_service.public_profile(user_id)
