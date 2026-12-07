from fastapi import APIRouter, Depends

from app.api.deps import AuthContext, ensure_self_or_admin, require_client
from app.services import recommendations as recommendations_service

router = APIRouter(tags=["recommendations"])


@router.get("/clients/{customer_id}/recommendations")
def recommendations(
    customer_id: str,
    context: AuthContext = Depends(require_client),
) -> list[dict]:
    ensure_self_or_admin(context, customer_id)
    return recommendations_service.recommendations(customer_id)
