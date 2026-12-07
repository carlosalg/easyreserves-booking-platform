from fastapi import APIRouter, Depends

from app.api.deps import AuthContext, ensure_self_or_admin, get_current_account
from app.schemas.users import UserUpdate
from app.services import users as users_service

router = APIRouter(tags=["users"])


@router.get("/users/{user_id}")
def get_user(
    user_id: str,
    context: AuthContext = Depends(get_current_account),
) -> dict:
    ensure_self_or_admin(context, user_id)
    return users_service.get_account(user_id)


@router.patch("/users/{user_id}")
def update_user(
    user_id: str,
    data: UserUpdate,
    context: AuthContext = Depends(get_current_account),
) -> dict:
    ensure_self_or_admin(context, user_id)
    return users_service.update_account(user_id, data)
