from uuid import uuid4

from fastapi import HTTPException

from app.core.datetime import as_utc, utc_now
from app.repositories import events_repo, users_repo
from app.schemas.events import EventIn


def create_event(data: EventIn) -> dict:
    owner = users_repo.get(data.company_id)
    if not owner or owner["role"] != "COMPANY":
        raise HTTPException(status_code=403, detail="Se requiere una cuenta de empresa")
    if as_utc(data.date) <= utc_now():
        raise HTTPException(status_code=422, detail="La fecha y hora del evento deben ser futuras")
    item = data.model_dump()
    item["date"] = as_utc(data.date)
    item.update(
        id=str(uuid4()),
        reserved=0,
        status="PUBLISHED",
        created_at=utc_now().isoformat(),
    )
    events_repo.put(item["id"], item)
    return item


def list_events() -> list[dict]:
    return events_repo.all()
