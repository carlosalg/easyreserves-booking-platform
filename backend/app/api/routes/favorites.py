from fastapi import APIRouter, Depends

from app.api.deps import AuthContext, ensure_self_or_admin, require_client
from app.services import favorites as favorites_service

router = APIRouter(tags=["favorites"])


@router.get("/clients/{customer_id}/favorites")
def list_favorites(
    customer_id: str,
    context: AuthContext = Depends(require_client),
) -> list[dict]:
    ensure_self_or_admin(context, customer_id)
    return favorites_service.list_favorites(customer_id)


@router.post("/clients/{customer_id}/favorites/{event_id}")
def add_favorite(
    customer_id: str,
    event_id: str,
    context: AuthContext = Depends(require_client),
) -> dict:
    ensure_self_or_admin(context, customer_id)
    return favorites_service.add_favorite(customer_id, event_id)


@router.delete("/clients/{customer_id}/favorites/{event_id}")
def remove_favorite(
    customer_id: str,
    event_id: str,
    context: AuthContext = Depends(require_client),
) -> dict:
    ensure_self_or_admin(context, customer_id)
    return favorites_service.remove_favorite(customer_id, event_id)
