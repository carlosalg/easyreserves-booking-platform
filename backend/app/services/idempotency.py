import hashlib
import json
import re
from typing import Any

from fastapi import HTTPException

from app.core.config import settings
from app.core.datetime import utc_now
from app.core.metrics import metrics
from app.repositories import repositories

IDEMPOTENCY_KEY_MIN_LENGTH = 8
IDEMPOTENCY_KEY_MAX_LENGTH = 128
_IDEMPOTENCY_KEY_PATTERN = re.compile(r"^[A-Za-z0-9._:-]+$")

# Operaciones críticas. La clave se aísla por usuario y por operación.
OPERATION_BOOKING_CREATE = "booking.create"
OPERATION_BOOKING_CANCEL = "booking.cancel"
OPERATION_BOOKING_CANCEL_ADMIN = "booking.cancel.admin"
OPERATION_BOOKING_ATTENDANCE = "booking.attendance"
OPERATION_EVENT_CREATE = "event.create"
OPERATION_EXPENSE_CREATE = "expense.create"


def validate_key(value: str | None) -> str:
    if value is None or not value.strip():
        raise HTTPException(
            status_code=400,
            detail="El encabezado Idempotency-Key es obligatorio.",
        )
    key = value.strip()
    if not (
        IDEMPOTENCY_KEY_MIN_LENGTH
        <= len(key)
        <= IDEMPOTENCY_KEY_MAX_LENGTH
    ) or not _IDEMPOTENCY_KEY_PATTERN.fullmatch(key):
        raise HTTPException(
            status_code=400,
            detail=(
                "Idempotency-Key debe tener entre 8 y 128 caracteres y "
                "usar letras, números, punto, guion, guion bajo o dos puntos."
            ),
        )
    return key


def fingerprint(payload: Any) -> str:
    canonical = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def mismatch() -> HTTPException:
    metrics.increment("idempotency.conflicts", labels={"reason": "mismatch"})
    return HTTPException(
        status_code=409,
        detail=(
            "La clave de idempotencia ya fue usada con un contenido "
            "diferente."
        ),
    )


def in_progress() -> HTTPException:
    metrics.increment("idempotency.conflicts", labels={"reason": "in_progress"})
    return HTTPException(
        status_code=409,
        detail=(
            "Ya hay una solicitud en proceso con esta clave de "
            "idempotencia. Reintenta con la misma clave."
        ),
    )


def replay_or_raise(record: dict[str, Any], expected_fingerprint: str) -> dict:
    if record.get("fingerprint") != expected_fingerprint:
        raise mismatch()
    response = record.get("response")
    if not isinstance(response, dict):
        raise HTTPException(
            status_code=500,
            detail="El resultado idempotente almacenado no es válido.",
        )
    return response


def replay(
    owner_id: str,
    operation: str,
    key: str,
    expected_fingerprint: str,
) -> dict | None:
    record = repositories.idempotency.get(owner_id, operation, key)
    if record is None:
        return None
    metrics.increment("idempotency.replays")
    return replay_or_raise(record, expected_fingerprint)


def build_record(
    owner_id: str,
    operation: str,
    key: str,
    expected_fingerprint: str,
    response: dict,
    status_code: int = 200,
) -> dict[str, Any]:
    now = utc_now()
    return {
        "owner_id": owner_id,
        "operation": operation,
        "key": key,
        "fingerprint": expected_fingerprint,
        "status_code": status_code,
        "response": response,
        "created_at": now.isoformat(),
        "expires_at": int(now.timestamp())
        + settings.idempotency_ttl_hours * 3600,
    }
