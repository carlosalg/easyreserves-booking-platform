from uuid import uuid4

from fastapi import HTTPException

from app.core.datetime import utc_now
from app.core.logging import get_logger
from app.core.metrics import metrics
from app.core.temporal import normalize_event_times
from app.repositories import events_repo, repositories, reviews_repo, users_repo
from app.repositories.base import PersistenceBusyError, PersistenceConflictError
from app.schemas.events import EventIn
from app.services import idempotency as idem
from app.services import notifications as notification_service
from app.services import policies

logger = get_logger("events")


def event_view(event: dict) -> dict:
    """Añade datos derivados que el frontend necesita para pintar una ficha.

    No se guardan en el evento: la calificación y la disponibilidad se calculan
    con los repositorios actuales para que sigan siendo correctas al cambiar.
    """

    view = dict(event)
    view.pop("version", None)
    starts_at = policies.event_start(event)
    ends_at = policies.event_end(event)
    view["date"] = starts_at
    view["starts_at"] = starts_at.isoformat()
    view["ends_at"] = ends_at.isoformat() if ends_at else None
    view["timezone"] = event.get("timezone")
    company = users_repo.get(event.get("company_id", "")) or {}
    reviews = reviews_repo.list_by_event(event["id"])
    total = sum(review["stars"] for review in reviews)
    view["company_name"] = company.get("name")
    view["reviews_count"] = len(reviews)
    view["rating"] = round(total / len(reviews), 2) if reviews else None
    view["available"] = max(0, event["capacity"] - event["reserved"])
    view.update(policies.event_policy_view(event))
    return view


def create_event(
    data: EventIn,
    idempotency_key: str | None = None,
) -> dict:
    if not data.company_id:
        raise HTTPException(
            status_code=422,
            detail="La empresa propietaria es obligatoria",
        )
    owner_id = data.company_id
    operation = idem.OPERATION_EVENT_CREATE
    request_fingerprint = idem.fingerprint(
        {
            "company_id": owner_id,
            "payload": data.model_dump(mode="json"),
        }
    )

    if idempotency_key:
        replayed = idem.replay(
            owner_id,
            operation,
            idempotency_key,
            request_fingerprint,
        )
        if replayed is not None:
            return replayed
    try:
        with repositories.transaction() as tx:
            if idempotency_key:
                existing = tx.get_idempotency(
                    owner_id,
                    operation,
                    idempotency_key,
                )
                if existing:
                    return idem.replay_or_raise(
                        existing,
                        request_fingerprint,
                    )
            owner = tx.get_user(data.company_id)
            if not owner or owner["role"] != "COMPANY":
                raise HTTPException(
                    status_code=403,
                    detail="Se requiere una cuenta de empresa",
                )
            starts_at, ends_at, timezone_name = normalize_event_times(
                data.starts_at,
                data.ends_at,
                data.timezone,
                legacy_date=data.date,
            )
            item = data.model_dump()
            item["date"] = starts_at
            item["starts_at"] = starts_at
            item["ends_at"] = ends_at
            item["timezone"] = timezone_name
            item.update(
                id=str(uuid4()),
                reserved=0,
                version=1,
                status="PUBLISHED",
                created_at=utc_now().isoformat(),
            )
            item = tx.put_event(item, expected_version=None)
            tx.record_audit(
                "EVENT",
                item["id"],
                "EVENT_CREATED",
                item["company_id"],
            )
            notification_service.event_published(tx, item, owner)
            response = event_view(item)
            if idempotency_key:
                tx.put_idempotency(
                    idem.build_record(
                        owner_id,
                        operation,
                        idempotency_key,
                        request_fingerprint,
                        response,
                    )
                )
            metrics.increment("events.created")
            logger.info(
                "event_created",
                extra={
                    "operation": "event.create",
                    "event_id": item["id"],
                },
            )
            return response
    except PersistenceConflictError as error:
        metrics.increment("events.conflict", labels={"operation": "create"})
        if idempotency_key:
            replayed = idem.replay(
                owner_id,
                operation,
                idempotency_key,
                request_fingerprint,
            )
            if replayed is not None:
                return replayed
        raise HTTPException(
            status_code=409,
            detail=str(error) or "El evento entró en conflicto con otra solicitud.",
        ) from error
    except PersistenceBusyError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error


def list_events() -> list[dict]:
    events = events_repo.list_all()
    events.sort(key=policies.event_start)
    return [event_view(event) for event in events]


def get_event(event_id: str) -> dict:
    event = events_repo.get(event_id)
    if not event:
        raise HTTPException(status_code=404, detail="Evento no encontrado")
    return event_view(event)
