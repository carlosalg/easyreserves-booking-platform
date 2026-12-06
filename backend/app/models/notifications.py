from typing import TypedDict


NOTIFICATION_PENDING = "PENDING"
NOTIFICATION_PROCESSING = "PROCESSING"
NOTIFICATION_SENT = "SENT"
NOTIFICATION_RETRY = "RETRY"
NOTIFICATION_FAILED = "FAILED"

NOTIFICATION_STATUSES = {
    NOTIFICATION_PENDING,
    NOTIFICATION_PROCESSING,
    NOTIFICATION_SENT,
    NOTIFICATION_RETRY,
    NOTIFICATION_FAILED,
}
NOTIFICATION_TERMINAL_STATUSES = {
    NOTIFICATION_SENT,
    NOTIFICATION_FAILED,
}


class NotificationRecord(TypedDict, total=False):
    id: str
    version: int
    reference_type: str
    reference_id: str
    owner_id: str
    type: str
    channel: str
    recipient_email: str | None
    payload: dict
    status: str
    attempts: int
    max_attempts: int
    next_attempt_at: str
    lease_expires_at: str | None
    created_at: str
    updated_at: str
    sent_at: str | None
    last_error: str | None
    deduplication_key: str
    provider_message_id: str | None
