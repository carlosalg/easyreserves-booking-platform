from fastapi import APIRouter, Depends

from app.api.deps import AuthContext, require_company, require_idempotency_key
from app.schemas.events import EventIn
from app.services import events as events_service

router = APIRouter(tags=["events"])


@router.post("/events")
def create_event(
    data: EventIn,
    context: AuthContext = Depends(require_company),
    idempotency_key: str = Depends(require_idempotency_key),
) -> dict:
    # La empresa propietaria sale del token, no del cuerpo de la petición.
    payload = data.model_copy(update={"company_id": context.account["id"]})
    return events_service.create_event(payload, idempotency_key)


@router.get("/events")
def list_events() -> list[dict]:
    return events_service.list_events()


@router.get("/events/{event_id}")
def get_event(event_id: str) -> dict:
    return events_service.get_event(event_id)
