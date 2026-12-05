from fastapi import HTTPException

from app.core.datetime import as_utc, utc_now
from app.repositories import bookings_repo, events_repo, users_repo
from app.services.events import event_view


def recommendations(customer_id: str) -> list[dict]:
    user = users_repo.get(customer_id)
    if not user or user["role"] != "CLIENT":
        raise HTTPException(status_code=403, detail="Se requiere una cuenta de cliente")

    past = [b for b in bookings_repo.all() if b["customer_id"] == customer_id]
    categories: dict[str, int] = {}
    for booking in past:
        event = events_repo.get(booking["event_id"])
        if event:
            categories[event["category"]] = categories.get(event["category"], 0) + 1

    reserved = {booking["event_id"] for booking in past}
    now = utc_now()
    candidates = []
    for event in events_repo.all():
        if event["id"] in reserved:
            continue
        if event["status"] != "PUBLISHED":
            continue
        if event["capacity"] <= event["reserved"]:
            continue
        if as_utc(event["date"]) < now:
            continue
        candidates.append(event)

    candidates.sort(
        key=lambda event: (
            categories.get(event["category"], 0) * 4
            + (3 if event["city"].lower() == user["city"].lower() else 0)
        ),
        reverse=True,
    )
    return [
        {
            "event": event_view(event),
            "reason": "Coincide con tus categorías o ubicación habitual",
        }
        for event in candidates[:10]
    ]
