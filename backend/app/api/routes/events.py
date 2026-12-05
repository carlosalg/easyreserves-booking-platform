from fastapi import APIRouter

from app.schemas.events import EventIn
from app.services import events as events_service

router = APIRouter(tags=["events"])


@router.post("/events")
def create_event(data: EventIn) -> dict:
    return events_service.create_event(data)


@router.get("/events")
def list_events() -> list[dict]:
    return events_service.list_events()


@router.get("/events/{event_id}")
def get_event(event_id: str) -> dict:
    return events_service.get_event(event_id)
