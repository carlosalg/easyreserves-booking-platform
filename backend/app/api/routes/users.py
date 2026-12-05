from fastapi import APIRouter

from app.schemas.users import UserIn
from app.services import users as users_service

router = APIRouter(tags=["users"])


@router.post("/users")
def create_user(data: UserIn) -> dict:
    return users_service.create_user(data)
