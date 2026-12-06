from uuid import uuid4

from fastapi import HTTPException

from app.core.datetime import utc_now
from app.repositories import events_repo, favorites_repo, repositories, users_repo
from app.repositories.base import PersistenceBusyError, PersistenceConflictError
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
    for favorite in favorites_repo.list_by_customer(customer_id):
        event = events_repo.get(favorite["event_id"])
        if not event:
            continue
        view = event_view(event)
        view["favorited_at"] = favorite.get("created_at")
        items.append(view)
    items.sort(key=lambda item: item.get("favorited_at", ""), reverse=True)
    return items


def add_favorite(customer_id: str, event_id: str) -> dict:
    try:
        with repositories.transaction() as tx:
            user = tx.get_user(customer_id)
            if not user:
                raise HTTPException(status_code=404, detail="Cuenta no encontrada")
            if user.get("role") != "CLIENT":
                raise HTTPException(
                    status_code=403,
                    detail="Se requiere una cuenta de cliente",
                )
            if not tx.get_event(event_id):
                raise HTTPException(status_code=404, detail="Evento no encontrado")

            existing = tx.get_favorite(customer_id, event_id)
            if not existing:
                favorite = {
                    "id": str(uuid4()),
                    "customer_id": customer_id,
                    "event_id": event_id,
                    "created_at": utc_now().isoformat(),
                }
                favorite = tx.put_favorite(favorite)
                tx.record_audit(
                    "FAVORITE",
                    favorite["id"],
                    "FAVORITE_ADDED",
                    customer_id,
                    {"event_id": event_id},
                )
        return {"event_id": event_id, "favorited": True}
    except PersistenceConflictError as error:
        # Dos solicitudes simultáneas pueden intentar crear el mismo favorito.
        # El resultado idempotente es el mismo: queda favorito una sola vez.
        if favorites_repo.get_by_customer_event(customer_id, event_id):
            return {"event_id": event_id, "favorited": True}
        raise HTTPException(
            status_code=409,
            detail="El favorito entró en conflicto con otra solicitud.",
        ) from error
    except PersistenceBusyError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error


def remove_favorite(customer_id: str, event_id: str) -> dict:
    try:
        with repositories.transaction() as tx:
            user = tx.get_user(customer_id)
            if not user:
                raise HTTPException(status_code=404, detail="Cuenta no encontrada")
            if user.get("role") != "CLIENT":
                raise HTTPException(
                    status_code=403,
                    detail="Se requiere una cuenta de cliente",
                )
            existing = tx.get_favorite(customer_id, event_id)
            if existing:
                tx.delete_favorite(customer_id, event_id)
                tx.record_audit(
                    "FAVORITE",
                    existing["id"],
                    "FAVORITE_REMOVED",
                    customer_id,
                    {"event_id": event_id},
                )
        return {"event_id": event_id, "favorited": False}
    except PersistenceConflictError as error:
        # Si otro proceso ya lo eliminó, el resultado observable es el mismo.
        if not favorites_repo.get_by_customer_event(customer_id, event_id):
            return {"event_id": event_id, "favorited": False}
        raise HTTPException(
            status_code=409,
            detail="El favorito cambió mientras se eliminaba.",
        ) from error
    except PersistenceBusyError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
