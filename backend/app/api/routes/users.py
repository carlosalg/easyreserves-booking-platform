from fastapi import APIRouter

from app.schemas.users import UserIn, UserUpdate
from app.services import users as users_service

router = APIRouter(tags=["users"])


@router.post("/users")
def create_user(data: UserIn) -> dict:
    return users_service.account_view(users_service.create_user(data))


@router.get("/users/{user_id}")
def get_user(user_id: str) -> dict:
    return users_service.get_account(user_id)


@router.patch("/users/{user_id}")
def update_user(user_id: str, data: UserUpdate) -> dict:
    return users_service.update_account(user_id, data)
