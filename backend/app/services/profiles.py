from fastapi import HTTPException

from app.repositories import bookings_repo, events_repo, users_repo
from app.services.events import event_view


def public_profile(user_id: str) -> dict:
    user = users_repo.get(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Perfil no encontrado")
    # Nunca devolver documento, correo, teléfono ni dirección al perfil público.
    public_fields = (
        "id",
        "name",
        "role",
        "country",
        "department",
        "city",
        "bio",
        "avatar",
        "show_activity",
    )
    profile = {key: user.get(key) for key in public_fields}
    profile["events"] = [
        event_view(event)
        for event in events_repo.all()
        if event["company_id"] == user_id and event["status"] == "PUBLISHED"
    ]
    if user.get("show_activity") and user["role"] == "CLIENT":
        profile["attended_events"] = [
            {"event_id": booking["event_id"], "status": booking["status"]}
            for booking in bookings_repo.all()
            if booking["customer_id"] == user_id and booking["status"] == "COMPLETED"
        ]
    else:
        profile["attended_events"] = []
    return profile
