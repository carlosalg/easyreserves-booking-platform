from uuid import uuid4

from fastapi import HTTPException

from app.core.datetime import utc_now
from app.repositories import events_repo, favorites_repo, users_repo
from app.services.events import event_view


def _require_client(customer_id: str) -> dict:
    user = users_repo.get(customer_id)
    if not user:
        raise HTTPException(status_code=404, detail="Cuenta no encontrada")
    if user.get("role") != "CLIENT":
        raise HTTPException(status_code=403, detail="Se requiere una cuenta de cliente")
    return user


def list_favorites(customer_id: str) -> list[dict]:
    _require_client(customer_id)
    items = []
    for favorite in favorites_repo.find(
        lambda record: record["customer_id"] == customer_id
    ):
        event = events_repo.get(favorite["event_id"])
        if not event:
            continue
        view = event_view(event)
        view["favorited_at"] = favorite.get("created_at")
        items.append(view)
    items.sort(key=lambda item: item.get("favorited_at", ""), reverse=True)
    return items


def add_favorite(customer_id: str, event_id: str) -> dict:
    _require_client(customer_id)
    if not events_repo.get(event_id):
        raise HTTPException(status_code=404, detail="Evento no encontrado")

    existing = favorites_repo.first(
        lambda record: record["customer_id"] == customer_id
        and record["event_id"] == event_id
    )
    if not existing:
        favorite = {
            "id": str(uuid4()),
            "customer_id": customer_id,
            "event_id": event_id,
            "created_at": utc_now().isoformat(),
        }
        favorites_repo.put(favorite["id"], favorite)
    return {"event_id": event_id, "favorited": True}


def remove_favorite(customer_id: str, event_id: str) -> dict:
    _require_client(customer_id)
    existing = favorites_repo.first(
        lambda record: record["customer_id"] == customer_id
        and record["event_id"] == event_id
    )
    if existing:
        favorites_repo.delete(existing["id"])
    return {"event_id": event_id, "favorited": False}
