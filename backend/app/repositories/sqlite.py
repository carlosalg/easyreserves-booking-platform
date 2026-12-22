import json
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from threading import RLock
from typing import Any, Iterator
from uuid import uuid4

from app.core.datetime import as_utc, utc_now
from app.core.identity import (
    auth_subject_lock_key,
    email_lock_key,
    normalize_email,
)
from app.repositories.base import (
    PersistenceBusyError,
    PersistenceConflictError,
    PersistenceError,
)


def _json_default(value: Any) -> Any:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    raise TypeError(f"No se puede serializar {type(value).__name__}")


class SqliteStore:
    """Almacén local persistente basado en SQLite.

    Guarda documentos JSON en una tabla con colección e id. Las operaciones
    compuestas usan `BEGIN IMMEDIATE` para bloquear escritores entre procesos,
    no solo entre hilos. Las claves únicas viven en una tabla aparte para no
    depender de JSON1.
    """

    def __init__(self, path: str, busy_timeout_ms: int = 5000) -> None:
        self.path = path
        self._busy_timeout_ms = busy_timeout_ms
        try:
            if path != ":memory:":
                Path(path).parent.mkdir(parents=True, exist_ok=True)
            self._connection = sqlite3.connect(
                path,
                timeout=busy_timeout_ms / 1000,
                check_same_thread=False,
            )
            self._connection.execute(f"PRAGMA busy_timeout = {int(busy_timeout_ms)}")
            self._ensure_schema()
            if path != ":memory:":
                self._connection.execute("PRAGMA journal_mode=WAL")
                self._connection.commit()
        except sqlite3.Error as error:
            raise PersistenceError("No se pudo abrir la base local") from error
        self._lock = RLock()

    def _ensure_schema(self) -> None:
        self._connection.execute(
            "CREATE TABLE IF NOT EXISTS records ("
            "collection TEXT NOT NULL, "
            "id TEXT NOT NULL, "
            "data TEXT NOT NULL, "
            "version INTEGER NOT NULL DEFAULT 0, "
            "PRIMARY KEY (collection, id))"
        )
        columns = {
            row[1]
            for row in self._connection.execute("PRAGMA table_info(records)").fetchall()
        }
        if "version" not in columns:
            self._connection.execute(
                "ALTER TABLE records ADD COLUMN version INTEGER NOT NULL DEFAULT 0"
            )
        self._connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_records_collection "
            "ON records (collection)"
        )
        self._connection.execute(
            "CREATE TABLE IF NOT EXISTS unique_keys ("
            "collection TEXT NOT NULL, "
            "key TEXT NOT NULL, "
            "item_id TEXT NOT NULL, "
            "PRIMARY KEY (collection, key))"
        )
        self._connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_unique_keys_item "
            "ON unique_keys (collection, item_id)"
        )
        self._connection.execute(
            "CREATE TABLE IF NOT EXISTS idempotency ("
            "owner_id TEXT NOT NULL, "
            "operation TEXT NOT NULL, "
            "key TEXT NOT NULL, "
            "fingerprint TEXT NOT NULL, "
            "status_code INTEGER NOT NULL, "
            "response TEXT NOT NULL, "
            "created_at TEXT NOT NULL, "
            "expires_at INTEGER NOT NULL, "
            "PRIMARY KEY (owner_id, operation, key))"
        )
        self._connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_idempotency_expires "
            "ON idempotency (expires_at)"
        )
        self._connection.execute(
            "CREATE TABLE IF NOT EXISTS notifications ("
            "id TEXT PRIMARY KEY, "
            "reference_type TEXT NOT NULL, "
            "reference_id TEXT NOT NULL, "
            "owner_id TEXT NOT NULL, "
            "type TEXT NOT NULL, "
            "channel TEXT NOT NULL, "
            "recipient_email TEXT, "
            "payload TEXT NOT NULL, "
            "status TEXT NOT NULL, "
            "attempts INTEGER NOT NULL DEFAULT 0, "
            "max_attempts INTEGER NOT NULL, "
            "next_attempt_at TEXT NOT NULL, "
            "lease_expires_at TEXT, "
            "created_at TEXT NOT NULL, "
            "updated_at TEXT NOT NULL, "
            "sent_at TEXT, "
            "last_error TEXT, "
            "deduplication_key TEXT NOT NULL UNIQUE, "
            "provider_message_id TEXT, "
            "version INTEGER NOT NULL DEFAULT 1)"
        )
        self._connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_notifications_due "
            "ON notifications (status, next_attempt_at)"
        )
        self._connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_notifications_lease "
            "ON notifications (status, lease_expires_at)"
        )
        self._connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_notifications_owner "
            "ON notifications (owner_id, created_at)"
        )
        self._migrate_events()
        self._backfill_unique_keys()
        self._connection.commit()

    def _migrate_events(self) -> None:
        """Añade starts_at/ends_at/timezone sin inventar finalización.

        Los eventos antiguos conservan su `date` como inicio real. `ends_at` y
        `timezone` quedan en None; no se estima una duración.
        """

        rows = self._connection.execute(
            "SELECT id, data, version FROM records WHERE collection = 'events'"
        ).fetchall()
        for item_id, raw, version in rows:
            data = json.loads(raw)
            start_value = data.get("starts_at") or data.get("date")
            if not start_value:
                continue
            try:
                starts_at = as_utc(start_value)
                end_value = data.get("ends_at")
                ends_at = as_utc(end_value) if end_value else None
            except (TypeError, ValueError):
                # Un registro corrupto no se reescribe silenciosamente.
                continue
            timezone_name = data.get("timezone")
            if isinstance(timezone_name, str):
                timezone_name = timezone_name.strip() or None
            migrated = dict(data)
            migrated["date"] = starts_at.isoformat()
            migrated["starts_at"] = starts_at.isoformat()
            migrated["ends_at"] = ends_at.isoformat() if ends_at else None
            migrated["timezone"] = timezone_name
            if migrated == data:
                continue
            new_version = int(version) + 1
            migrated["version"] = new_version
            self._connection.execute(
                "UPDATE records SET data = ?, version = ? "
                "WHERE collection = 'events' AND id = ?",
                (self._payload(migrated), new_version, item_id),
            )

    def _backfill_unique_keys(self) -> None:
        for collection in ("users", "bookings", "reviews", "favorites"):
            rows = self._connection.execute(
                "SELECT id, data FROM records WHERE collection = ?", (collection,)
            ).fetchall()
            for item_id, raw in rows:
                item = json.loads(raw)
                for key in self._keys_for(collection, item):
                    self._connection.execute(
                        "INSERT OR IGNORE INTO unique_keys (collection, key, item_id) "
                        "VALUES (?, ?, ?)",
                        (collection, key, item_id),
                    )

    @staticmethod
    def _keys_for(collection: str, item: dict[str, Any]) -> list[str]:
        if collection == "users":
            keys: list[str] = []
            email = normalize_email(item.get("email"))
            if email:
                keys.append(email_lock_key(email))
            subject = item.get("auth_subject") or item.get("cognito_sub")
            if isinstance(subject, str) and subject:
                keys.append(auth_subject_lock_key(subject))
            return keys
        if collection == "reviews":
            customer_id = item.get("customer_id")
            event_id = item.get("event_id")
            if customer_id and event_id:
                return [f"REVIEW#{event_id}#{customer_id}"]
        if collection == "favorites":
            customer_id = item.get("customer_id")
            event_id = item.get("event_id")
            if customer_id and event_id:
                return [f"FAVORITE#{customer_id}#{event_id}"]
        if collection == "bookings":
            ticket_code = item.get("ticket_code")
            if ticket_code:
                return [f"TICKET#{ticket_code}"]
        return []

    def _sync_unique_keys(
        self, collection: str, item_id: str, item: dict[str, Any]
    ) -> None:
        self._connection.execute(
            "DELETE FROM unique_keys WHERE collection = ? AND item_id = ?",
            (collection, item_id),
        )
        for key in self._keys_for(collection, item):
            try:
                self._connection.execute(
                    "INSERT INTO unique_keys (collection, key, item_id) "
                    "VALUES (?, ?, ?)",
                    (collection, key, item_id),
                )
            except sqlite3.IntegrityError as error:
                raise PersistenceConflictError(
                    "La operación entra en conflicto con un registro existente."
                ) from error

    def _row_data(self, collection: str, item_id: str) -> dict[str, Any] | None:
        row = self._connection.execute(
            "SELECT data, version FROM records WHERE collection = ? AND id = ?",
            (collection, item_id),
        ).fetchone()
        if row is None:
            return None
        data = json.loads(row[0])
        data["version"] = int(row[1])
        return data

    def get_user_by_unique_key(self, key: str) -> dict[str, Any] | None:
        """Resuelve un usuario por su clave única, sin recorrer la colección."""

        with self._lock:
            row = self._connection.execute(
                "SELECT item_id FROM unique_keys "
                "WHERE collection = 'users' AND key = ?",
                (key,),
            ).fetchone()
            if row is None:
                return None
            return self._row_data("users", row[0])

    def _list_data(self, collection: str) -> list[dict[str, Any]]:
        rows = self._connection.execute(
            "SELECT data, version FROM records WHERE collection = ? ORDER BY id",
            (collection,),
        ).fetchall()
        result = []
        for raw, version in rows:
            data = json.loads(raw)
            data["version"] = int(version)
            result.append(data)
        return result

    @staticmethod
    def _payload(item: dict[str, Any]) -> str:
        return json.dumps(item, ensure_ascii=False, default=_json_default)

    @staticmethod
    def _is_busy(error: sqlite3.Error) -> bool:
        message = str(error).lower()
        return "locked" in message or "busy" in message

    def _map_sqlite_error(self, error: sqlite3.Error, context: str) -> PersistenceError:
        if self._is_busy(error):
            mapped: PersistenceError = PersistenceBusyError(
                "La base local está ocupada; reintenta la operación."
            )
        else:
            mapped = PersistenceError(f"No se pudo {context}")
        mapped.__cause__ = error
        return mapped

    def _write_raw(
        self,
        collection: str,
        item_id: str,
        item: dict[str, Any],
        *,
        expected_version: int | None,
        expected_status: str | None = None,
        reservation_delta: int = 0,
    ) -> dict[str, Any]:
        if collection == "users":
            email = normalize_email(item.get("email"))
            if email:
                item["email"] = email
        current = self._row_data(collection, item_id)
        if expected_version is None:
            if current is not None:
                raise PersistenceConflictError("El registro ya existe.")
            new_version = 1
        else:
            if current is None:
                raise PersistenceConflictError("El registro ya no existe.")
            current_version = int(current.get("version", 0))
            if current_version != expected_version:
                raise PersistenceConflictError(
                    "El registro cambió desde que se leyó; vuelve a intentarlo."
                )
            new_version = current_version + 1

        if expected_status is not None:
            current_status = str((current or {}).get("status", ""))
            if current_status != expected_status:
                raise PersistenceConflictError(
                    "El estado del registro cambió; vuelve a intentarlo."
                )

        if reservation_delta:
            if current is None:
                raise PersistenceConflictError("El evento ya no existe.")
            current_reserved = int(current.get("reserved", 0))
            capacity = int(item.get("capacity", current.get("capacity", 0)))
            new_reserved = current_reserved + reservation_delta
            if reservation_delta > 0 and new_reserved > capacity:
                raise PersistenceConflictError("Cupos insuficientes")
            if reservation_delta < 0 and current_reserved < abs(reservation_delta):
                raise PersistenceConflictError(
                    "El cupo reservado no permite liberar esa cantidad."
                )
            item["reserved"] = new_reserved

        item["version"] = new_version
        payload = self._payload(item)
        try:
            if current is None:
                self._connection.execute(
                    "INSERT INTO records (collection, id, data, version) "
                    "VALUES (?, ?, ?, ?)",
                    (collection, item_id, payload, new_version),
                )
            else:
                cursor = self._connection.execute(
                    "UPDATE records SET data = ?, version = ? "
                    "WHERE collection = ? AND id = ? AND version = ?",
                    (payload, new_version, collection, item_id, current["version"]),
                )
                if cursor.rowcount != 1:
                    raise PersistenceConflictError(
                        "El registro cambió durante la escritura."
                    )
            self._sync_unique_keys(collection, item_id, item)
        except sqlite3.Error as error:
            raise self._map_sqlite_error(error, "guardar el registro") from error
        return item

    def get_idempotency(
        self, owner_id: str, operation: str, key: str
    ) -> dict[str, Any] | None:
        row = self._connection.execute(
            "SELECT fingerprint, status_code, response, created_at, expires_at "
            "FROM idempotency WHERE owner_id = ? AND operation = ? AND key = ?",
            (owner_id, operation, key),
        ).fetchone()
        if row is None:
            return None
        fingerprint, status_code, response, created_at, expires_at = row
        if int(expires_at) <= int(utc_now().timestamp()):
            return None
        return {
            "owner_id": owner_id,
            "operation": operation,
            "key": key,
            "fingerprint": fingerprint,
            "status_code": int(status_code),
            "response": json.loads(response),
            "created_at": created_at,
            "expires_at": int(expires_at),
        }

    def put_idempotency(self, record: dict[str, Any]) -> dict[str, Any]:
        now = int(utc_now().timestamp())
        self._connection.execute(
            "DELETE FROM idempotency "
            "WHERE owner_id = ? AND operation = ? AND key = ? AND expires_at <= ?",
            (
                record["owner_id"],
                record["operation"],
                record["key"],
                now,
            ),
        )
        try:
            self._connection.execute(
                "INSERT INTO idempotency "
                "(owner_id, operation, key, fingerprint, status_code, "
                "response, created_at, expires_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    record["owner_id"],
                    record["operation"],
                    record["key"],
                    record["fingerprint"],
                    int(record["status_code"]),
                    self._payload(record["response"]),
                    record["created_at"],
                    int(record["expires_at"]),
                ),
            )
        except sqlite3.IntegrityError as error:
            raise PersistenceConflictError(
                "La clave de idempotencia ya está registrada."
            ) from error
        return record

    @staticmethod
    def _notification_from_row(row: tuple[Any, ...]) -> dict[str, Any]:
        keys = (
            "id",
            "reference_type",
            "reference_id",
            "owner_id",
            "type",
            "channel",
            "recipient_email",
            "payload",
            "status",
            "attempts",
            "max_attempts",
            "next_attempt_at",
            "lease_expires_at",
            "created_at",
            "updated_at",
            "sent_at",
            "last_error",
            "deduplication_key",
            "provider_message_id",
            "version",
        )
        item = dict(zip(keys, row))
        item["payload"] = json.loads(item["payload"])
        item["attempts"] = int(item["attempts"])
        item["max_attempts"] = int(item["max_attempts"])
        item["version"] = int(item["version"])
        return item

    def _notification_row(self, notification_id: str) -> dict[str, Any] | None:
        row = self._connection.execute(
            "SELECT id, reference_type, reference_id, owner_id, type, channel, "
            "recipient_email, payload, status, attempts, max_attempts, "
            "next_attempt_at, lease_expires_at, created_at, updated_at, "
            "sent_at, last_error, deduplication_key, provider_message_id, version "
            "FROM notifications WHERE id = ?",
            (notification_id,),
        ).fetchone()
        return self._notification_from_row(row) if row else None

    def _insert_notification(self, item: dict[str, Any]) -> dict[str, Any]:
        try:
            cursor = self._connection.execute(
                "INSERT OR IGNORE INTO notifications ("
                "id, reference_type, reference_id, owner_id, type, channel, "
                "recipient_email, payload, status, attempts, max_attempts, "
                "next_attempt_at, lease_expires_at, created_at, updated_at, "
                "sent_at, last_error, deduplication_key, provider_message_id, "
                "version) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, "
                "?, ?, ?, ?, ?, ?)",
                (
                    item["id"],
                    item["reference_type"],
                    item["reference_id"],
                    item["owner_id"],
                    item["type"],
                    item["channel"],
                    item.get("recipient_email"),
                    self._payload(item["payload"]),
                    item["status"],
                    int(item.get("attempts", 0)),
                    int(item["max_attempts"]),
                    item["next_attempt_at"],
                    item.get("lease_expires_at"),
                    item["created_at"],
                    item["updated_at"],
                    item.get("sent_at"),
                    item.get("last_error"),
                    item["deduplication_key"],
                    item.get("provider_message_id"),
                    int(item.get("version", 1)),
                ),
            )
            if cursor.rowcount == 0:
                existing = self._notification_row(item["id"])
                if existing is not None:
                    return existing
            return item
        except sqlite3.Error as error:
            raise self._map_sqlite_error(error, "guardar la notificación") from error

    def list_due_notifications(
        self, now: str, limit: int
    ) -> list[dict[str, Any]]:
        try:
            with self._lock:
                rows = self._connection.execute(
                    "SELECT id, reference_type, reference_id, owner_id, type, "
                    "channel, recipient_email, payload, status, attempts, "
                    "max_attempts, next_attempt_at, lease_expires_at, created_at, "
                    "updated_at, sent_at, last_error, deduplication_key, "
                    "provider_message_id, version "
                    "FROM notifications "
                    "WHERE (status IN ('PENDING', 'RETRY') AND next_attempt_at <= ?) "
                    "OR (status = 'PROCESSING' AND lease_expires_at IS NOT NULL "
                    "AND lease_expires_at <= ?) "
                    "ORDER BY next_attempt_at ASC LIMIT ?",
                    (now, now, limit),
                ).fetchall()
                return [self._notification_from_row(row) for row in rows]
        except sqlite3.Error as error:
            raise self._map_sqlite_error(error, "listar notificaciones") from error

    def notification_stats(self, now: str) -> dict[str, Any]:
        with self._lock:
            row = self._connection.execute(
                "SELECT "
                "SUM(CASE WHEN status IN ('PENDING', 'RETRY') THEN 1 ELSE 0 END), "
                "SUM(CASE WHEN status = 'RETRY' THEN 1 ELSE 0 END), "
                "SUM(CASE WHEN status = 'FAILED' THEN 1 ELSE 0 END), "
                "SUM(CASE WHEN status = 'PROCESSING' AND lease_expires_at IS NOT NULL "
                "AND lease_expires_at <= ? THEN 1 ELSE 0 END), "
                "MIN(CASE WHEN status IN ('PENDING', 'RETRY') THEN created_at END) "
                "FROM notifications",
                (now,),
            ).fetchone()
        return {
            "pending": int(row[0] or 0),
            "retry": int(row[1] or 0),
            "failed": int(row[2] or 0),
            "processing_expired": int(row[3] or 0),
            "oldest_pending_at": row[4],
        }

    def list_notifications_for_owner(
        self, owner_id: str, limit: int
    ) -> list[dict[str, Any]]:
        try:
            with self._lock:
                rows = self._connection.execute(
                    "SELECT id, reference_type, reference_id, owner_id, type, "
                    "channel, recipient_email, payload, status, attempts, "
                    "max_attempts, next_attempt_at, lease_expires_at, created_at, "
                    "updated_at, sent_at, last_error, deduplication_key, "
                    "provider_message_id, version "
                    "FROM notifications WHERE owner_id = ? "
                    "ORDER BY created_at DESC LIMIT ?",
                    (owner_id, limit),
                ).fetchall()
                return [self._notification_from_row(row) for row in rows]
        except sqlite3.Error as error:
            raise self._map_sqlite_error(error, "listar notificaciones") from error

    def claim_notification(
        self, notification_id: str, now: str, lease_until: str
    ) -> dict[str, Any] | None:
        with self.transaction():
            item = self._notification_row(notification_id)
            if item is None:
                return None
            status = item["status"]
            if status in {"PENDING", "RETRY"}:
                if item["next_attempt_at"] > now:
                    return None
            elif status == "PROCESSING":
                if not item.get("lease_expires_at") or item["lease_expires_at"] > now:
                    return None
            else:
                return None
            attempts = int(item["attempts"])
            if attempts >= int(item["max_attempts"]):
                self._mark_notification(
                    item,
                    status="FAILED",
                    error="Se agotaron los intentos antes de reclamar.",
                    sent_at=None,
                    provider_message_id=None,
                )
                return None
            item.update(
                status="PROCESSING",
                attempts=attempts + 1,
                lease_expires_at=lease_until,
                next_attempt_at=now,
                updated_at=now,
                version=int(item["version"]) + 1,
            )
            cursor = self._connection.execute(
                "UPDATE notifications SET status = ?, attempts = ?, "
                "lease_expires_at = ?, next_attempt_at = ?, updated_at = ?, "
                "version = ? WHERE id = ? AND version = ?",
                (
                    item["status"],
                    item["attempts"],
                    item["lease_expires_at"],
                    item["next_attempt_at"],
                    item["updated_at"],
                    item["version"],
                    item["id"],
                    int(item["version"]) - 1,
                ),
            )
            return item if cursor.rowcount == 1 else None

    def _mark_notification(
        self,
        item: dict[str, Any],
        *,
        status: str,
        error: str | None,
        sent_at: str | None,
        provider_message_id: str | None,
        next_attempt_at: str | None = None,
    ) -> dict[str, Any] | None:
        item.update(
            status=status,
            last_error=error,
            sent_at=sent_at,
            provider_message_id=provider_message_id,
            lease_expires_at=None,
            next_attempt_at=next_attempt_at or item["next_attempt_at"],
            updated_at=utc_now().isoformat(),
            version=int(item["version"]) + 1,
        )
        cursor = self._connection.execute(
            "UPDATE notifications SET status = ?, last_error = ?, sent_at = ?, "
            "provider_message_id = ?, lease_expires_at = NULL, "
            "next_attempt_at = ?, updated_at = ?, version = ? "
            "WHERE id = ? AND version = ?",
            (
                item["status"],
                item["last_error"],
                item["sent_at"],
                item["provider_message_id"],
                item["next_attempt_at"],
                item["updated_at"],
                item["version"],
                item["id"],
                int(item["version"]) - 1,
            ),
        )
        if cursor.rowcount != 1:
            return None
        return item

    def mark_notification_sent(
        self,
        notification_id: str,
        expected_version: int,
        sent_at: str,
        provider_message_id: str | None,
    ) -> dict[str, Any] | None:
        with self.transaction():
            item = self._notification_row(notification_id)
            if (
                item is None
                or item["status"] != "PROCESSING"
                or int(item["version"]) != expected_version
            ):
                return None
            return self._mark_notification(
                item,
                status="SENT",
                error=None,
                sent_at=sent_at,
                provider_message_id=provider_message_id,
            )

    def mark_notification_retry(
        self,
        notification_id: str,
        expected_version: int,
        error: str,
        next_attempt_at: str,
    ) -> dict[str, Any] | None:
        with self.transaction():
            item = self._notification_row(notification_id)
            if (
                item is None
                or item["status"] != "PROCESSING"
                or int(item["version"]) != expected_version
            ):
                return None
            if int(item["attempts"]) >= int(item["max_attempts"]):
                return self._mark_notification(
                    item,
                    status="FAILED",
                    error=error,
                    sent_at=None,
                    provider_message_id=None,
                )
            return self._mark_notification(
                item,
                status="RETRY",
                error=error,
                sent_at=None,
                provider_message_id=None,
                next_attempt_at=next_attempt_at,
            )

    def mark_notification_failed(
        self,
        notification_id: str,
        expected_version: int,
        error: str,
    ) -> dict[str, Any] | None:
        with self.transaction():
            item = self._notification_row(notification_id)
            if (
                item is None
                or item["status"] != "PROCESSING"
                or int(item["version"]) != expected_version
            ):
                return None
            return self._mark_notification(
                item,
                status="FAILED",
                error=error,
                sent_at=None,
                provider_message_id=None,
            )

    def clear_notifications(self) -> None:
        try:
            with self._lock, self._connection:
                self._connection.execute("DELETE FROM notifications")
        except sqlite3.Error as error:
            raise self._map_sqlite_error(error, "limpiar notificaciones") from error

    def put(self, collection: str, item_id: str, item: dict[str, Any]) -> dict[str, Any]:
        """Upsert administrativo. Las operaciones de negocio usan `transaction`."""

        try:
            with self._lock, self._connection:
                if collection == "users":
                    email = normalize_email(item.get("email"))
                    if email:
                        item["email"] = email
                current = self._row_data(collection, item_id)
                current_version = int((current or {}).get("version", 0))
                requested_version = item.get("version")
                if requested_version is None:
                    item["version"] = current_version + 1 if current else 1
                else:
                    item["version"] = int(requested_version)
                self._connection.execute(
                    "INSERT INTO records (collection, id, data, version) "
                    "VALUES (?, ?, ?, ?) "
                    "ON CONFLICT(collection, id) DO UPDATE SET "
                    "data = excluded.data, version = excluded.version",
                    (
                        collection,
                        item_id,
                        self._payload(item),
                        int(item["version"]),
                    ),
                )
                self._sync_unique_keys(collection, item_id, item)
            return item
        except sqlite3.Error as error:
            raise self._map_sqlite_error(error, "guardar el registro") from error

    def get(self, collection: str, item_id: str) -> dict[str, Any] | None:
        try:
            with self._lock:
                return self._row_data(collection, item_id)
        except sqlite3.Error as error:
            raise self._map_sqlite_error(error, "leer el registro") from error

    def delete(self, collection: str, item_id: str) -> bool:
        try:
            with self._lock, self._connection:
                return self._delete_raw(collection, item_id)
        except sqlite3.Error as error:
            raise self._map_sqlite_error(error, "eliminar el registro") from error

    def _delete_raw(self, collection: str, item_id: str) -> bool:
        cursor = self._connection.execute(
            "DELETE FROM records WHERE collection = ? AND id = ?",
            (collection, item_id),
        )
        self._connection.execute(
            "DELETE FROM unique_keys WHERE collection = ? AND item_id = ?",
            (collection, item_id),
        )
        return cursor.rowcount > 0

    def list_all(self, collection: str) -> list[dict[str, Any]]:
        try:
            with self._lock:
                return self._list_data(collection)
        except sqlite3.Error as error:
            raise self._map_sqlite_error(error, "listar la colección") from error

    def clear(self, collection: str) -> None:
        try:
            with self._lock, self._connection:
                self._connection.execute(
                    "DELETE FROM records WHERE collection = ?", (collection,)
                )
                self._connection.execute(
                    "DELETE FROM unique_keys WHERE collection = ?", (collection,)
                )
        except sqlite3.Error as error:
            raise self._map_sqlite_error(error, "limpiar la colección") from error

    def clear_idempotency(self) -> None:
        try:
            with self._lock, self._connection:
                self._connection.execute("DELETE FROM idempotency")
        except sqlite3.Error as error:
            raise self._map_sqlite_error(error, "limpiar idempotencia") from error

    def ping(self) -> None:
        with self._lock:
            self._connection.execute("SELECT 1").fetchone()

    @contextmanager
    def transaction(self) -> Iterator["SqliteTransaction"]:
        """Inicia una transacción de escritura entre procesos con BEGIN IMMEDIATE."""

        with self._lock:
            try:
                self._connection.execute("BEGIN IMMEDIATE")
            except sqlite3.OperationalError as error:
                raise self._map_sqlite_error(error, "iniciar la transacción") from error
            transaction = SqliteTransaction(self)
            try:
                yield transaction
            except BaseException:
                self._connection.rollback()
                raise
            else:
                try:
                    self._connection.commit()
                except sqlite3.Error as error:
                    self._connection.rollback()
                    raise self._map_sqlite_error(error, "confirmar la transacción") from error

    def close(self) -> None:
        with self._lock:
            self._connection.close()


class SqliteTransaction:
    def __init__(self, store: SqliteStore) -> None:
        self._store = store

    def get_user(self, user_id: str) -> dict[str, Any] | None:
        return self._store._row_data("users", user_id)

    def get_user_by_email(self, email: str) -> dict[str, Any] | None:
        return self._store.get_user_by_unique_key(email_lock_key(email))

    def get_user_by_auth_subject(self, subject: str) -> dict[str, Any] | None:
        return self._store.get_user_by_unique_key(
            auth_subject_lock_key(subject)
        )

    def get_event(self, event_id: str) -> dict[str, Any] | None:
        return self._store._row_data("events", event_id)

    def get_booking(self, booking_id: str) -> dict[str, Any] | None:
        return self._store._row_data("bookings", booking_id)

    def list_bookings_by_customer(self, customer_id: str) -> list[dict[str, Any]]:
        return [
            booking
            for booking in self._store._list_data("bookings")
            if booking.get("customer_id") == customer_id
        ]

    def get_review(
        self, customer_id: str, event_id: str
    ) -> dict[str, Any] | None:
        return next(
            (
                review
                for review in self._store._list_data("reviews")
                if review.get("customer_id") == customer_id
                and review.get("event_id") == event_id
            ),
            None,
        )

    def get_favorite(
        self, customer_id: str, event_id: str
    ) -> dict[str, Any] | None:
        return next(
            (
                favorite
                for favorite in self._store._list_data("favorites")
                if favorite.get("customer_id") == customer_id
                and favorite.get("event_id") == event_id
            ),
            None,
        )

    def get_idempotency(
        self, owner_id: str, operation: str, key: str
    ) -> dict[str, Any] | None:
        return self._store.get_idempotency(owner_id, operation, key)

    def put_user(
        self,
        item: dict[str, Any],
        *,
        expected_version: int | None,
        previous_email: str | None = None,
        previous_auth_subject: str | None = None,
    ) -> dict[str, Any]:
        # `previous_*` no se necesita en SQLite: las claves del registro se
        # reemplazan dentro de la misma transacción.
        del previous_email, previous_auth_subject
        return self._store._write_raw(
            "users",
            item["id"],
            item,
            expected_version=expected_version,
        )

    def delete_user(self, user: dict[str, Any]) -> None:
        if not self._store._delete_raw("users", user["id"]):
            raise PersistenceConflictError("La cuenta ya no existe.")

    def put_event(
        self,
        item: dict[str, Any],
        *,
        expected_version: int | None,
        reservation_delta: int = 0,
    ) -> dict[str, Any]:
        return self._store._write_raw(
            "events",
            item["id"],
            item,
            expected_version=expected_version,
            reservation_delta=reservation_delta,
        )

    def put_booking(
        self,
        item: dict[str, Any],
        *,
        expected_version: int | None,
        expected_status: str | None = None,
    ) -> dict[str, Any]:
        return self._store._write_raw(
            "bookings",
            item["id"],
            item,
            expected_version=expected_version,
            expected_status=expected_status,
        )

    def put_ledger(self, item: dict[str, Any]) -> dict[str, Any]:
        return self._store._write_raw(
            "ledger", item["id"], item, expected_version=None
        )

    def put_review(self, item: dict[str, Any]) -> dict[str, Any]:
        return self._store._write_raw(
            "reviews", item["id"], item, expected_version=None
        )

    def put_favorite(self, item: dict[str, Any]) -> dict[str, Any]:
        return self._store._write_raw(
            "favorites", item["id"], item, expected_version=None
        )

    def delete_favorite(self, customer_id: str, event_id: str) -> None:
        favorite = self.get_favorite(customer_id, event_id)
        if favorite is None:
            raise PersistenceConflictError("El favorito ya no existe.")
        if not self._store._delete_raw("favorites", favorite["id"]):
            raise PersistenceConflictError("El favorito ya no existe.")

    def put_idempotency(self, record: dict[str, Any]) -> dict[str, Any]:
        return self._store.put_idempotency(record)

    def put_notification(self, item: dict[str, Any]) -> dict[str, Any]:
        return self._store._insert_notification(item)

    def record_audit(
        self,
        entity_type: str,
        entity_id: str,
        action: str,
        actor_id: str | None,
        details: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        entry = {
            "id": str(uuid4()),
            "entity_type": entity_type,
            "entity_id": entity_id,
            "action": action,
            "actor_id": actor_id,
            "details": details or {},
            "created_at": utc_now().isoformat(),
        }
        return self._store._write_raw(
            "audit", entry["id"], entry, expected_version=None
        )


class _SqliteRepository:
    collection: str

    def __init__(self, store: SqliteStore) -> None:
        self._store = store

    def get(self, item_id: str) -> dict[str, Any] | None:
        return self._store.get(self.collection, item_id)

    def put(self, item_id: str, item: dict[str, Any]) -> dict[str, Any]:
        return self._store.put(self.collection, item_id, item)

    def delete(self, item_id: str) -> bool:
        return self._store.delete(self.collection, item_id)

    def clear(self) -> None:
        self._store.clear(self.collection)

    def list_all(self) -> list[dict[str, Any]]:
        return self._store.list_all(self.collection)


class SqliteUserRepository(_SqliteRepository):
    collection = "users"

    def get_by_email(self, email: str) -> dict[str, Any] | None:
        return self._store.get_user_by_unique_key(email_lock_key(email))

    def get_by_auth_subject(self, subject: str) -> dict[str, Any] | None:
        return self._store.get_user_by_unique_key(
            auth_subject_lock_key(subject)
        )


class SqliteEventRepository(_SqliteRepository):
    collection = "events"

    def list_by_company(self, company_id: str) -> list[dict[str, Any]]:
        return [
            event
            for event in self.list_all()
            if event.get("company_id") == company_id
        ]


class SqliteBookingRepository(_SqliteRepository):
    collection = "bookings"

    def list_by_customer(self, customer_id: str) -> list[dict[str, Any]]:
        return [
            booking
            for booking in self.list_all()
            if booking.get("customer_id") == customer_id
        ]

    def list_by_company(self, company_id: str) -> list[dict[str, Any]]:
        return [
            booking
            for booking in self.list_all()
            if booking.get("company_id") == company_id
        ]

    def list_by_event(self, event_id: str) -> list[dict[str, Any]]:
        return [
            booking
            for booking in self.list_all()
            if booking.get("event_id") == event_id
        ]

    def get_by_customer_event(
        self, customer_id: str, event_id: str
    ) -> dict[str, Any] | None:
        return next(
            (
                booking
                for booking in self.list_all()
                if booking.get("customer_id") == customer_id
                and booking.get("event_id") == event_id
                and booking.get("status") == "CONFIRMED"
            ),
            None,
        )


class SqliteLedgerRepository(_SqliteRepository):
    collection = "ledger"

    def list_by_event(self, event_id: str) -> list[dict[str, Any]]:
        return [
            entry for entry in self.list_all() if entry.get("event_id") == event_id
        ]

    def list_by_event_ids(self, event_ids: set[str]) -> list[dict[str, Any]]:
        return [
            entry
            for entry in self.list_all()
            if entry.get("event_id") in event_ids
        ]

    def all(self) -> list[dict[str, Any]]:
        return self.list_all()


class SqliteReviewRepository(_SqliteRepository):
    collection = "reviews"

    def list_by_event(self, event_id: str) -> list[dict[str, Any]]:
        return [
            review for review in self.list_all() if review.get("event_id") == event_id
        ]

    def get_by_customer_event(
        self, customer_id: str, event_id: str
    ) -> dict[str, Any] | None:
        return next(
            (
                review
                for review in self.list_all()
                if review.get("customer_id") == customer_id
                and review.get("event_id") == event_id
            ),
            None,
        )


class SqliteFavoriteRepository(_SqliteRepository):
    collection = "favorites"

    def list_by_customer(self, customer_id: str) -> list[dict[str, Any]]:
        return [
            favorite
            for favorite in self.list_all()
            if favorite.get("customer_id") == customer_id
        ]

    def get_by_customer_event(
        self, customer_id: str, event_id: str
    ) -> dict[str, Any] | None:
        return next(
            (
                favorite
                for favorite in self.list_all()
                if favorite.get("customer_id") == customer_id
                and favorite.get("event_id") == event_id
            ),
            None,
        )

    def delete_by_customer_event(self, customer_id: str, event_id: str) -> bool:
        favorite = self.get_by_customer_event(customer_id, event_id)
        if not favorite:
            return False
        return self.delete(favorite["id"])


class SqliteAuditRepository:
    """Auditoría local; se implementa aparte para no mezclar su colección."""

    def __init__(self, store: SqliteStore) -> None:
        self._store = store

    def record(
        self,
        entity_type: str,
        entity_id: str,
        action: str,
        actor_id: str | None,
        details: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        entry = {
            "id": str(uuid4()),
            "entity_type": entity_type,
            "entity_id": entity_id,
            "action": action,
            "actor_id": actor_id,
            "details": details or {},
            "created_at": utc_now().isoformat(),
        }
        self._store.put("audit", entry["id"], entry)
        return entry

    def list_by_entity(
        self, entity_type: str, entity_id: str
    ) -> list[dict[str, Any]]:
        return [
            entry
            for entry in self._store.list_all("audit")
            if entry.get("entity_type") == entity_type
            and entry.get("entity_id") == entity_id
        ]

    def clear(self) -> None:
        self._store.clear("audit")


class SqliteIdempotencyRepository:
    def __init__(self, store: SqliteStore) -> None:
        self._store = store

    def get(
        self, owner_id: str, operation: str, key: str
    ) -> dict[str, Any] | None:
        with self._store._lock:
            return self._store.get_idempotency(owner_id, operation, key)

    def clear(self) -> None:
        self._store.clear_idempotency()


class SqliteNotificationRepository:
    def __init__(self, store: SqliteStore) -> None:
        self._store = store

    def get(self, notification_id: str) -> dict[str, Any] | None:
        return self._store._notification_row(notification_id)

    def list_due(self, now: str, limit: int) -> list[dict[str, Any]]:
        return self._store.list_due_notifications(now, limit)

    def list_for_owner(self, owner_id: str, limit: int) -> list[dict[str, Any]]:
        return self._store.list_notifications_for_owner(owner_id, limit)

    def stats(self, now: str) -> dict[str, Any]:
        return self._store.notification_stats(now)

    def claim(
        self, notification_id: str, now: str, lease_until: str
    ) -> dict[str, Any] | None:
        return self._store.claim_notification(notification_id, now, lease_until)

    def mark_sent(
        self,
        notification_id: str,
        expected_version: int,
        sent_at: str,
        provider_message_id: str | None,
    ) -> dict[str, Any] | None:
        return self._store.mark_notification_sent(
            notification_id, expected_version, sent_at, provider_message_id
        )

    def mark_retry(
        self,
        notification_id: str,
        expected_version: int,
        error: str,
        next_attempt_at: str,
    ) -> dict[str, Any] | None:
        return self._store.mark_notification_retry(
            notification_id, expected_version, error, next_attempt_at
        )

    def mark_failed(
        self, notification_id: str, expected_version: int, error: str
    ) -> dict[str, Any] | None:
        return self._store.mark_notification_failed(
            notification_id, expected_version, error
        )

    def clear(self) -> None:
        self._store.clear_notifications()


class SqliteRepositories:
    def __init__(self, path: str, busy_timeout_ms: int = 5000) -> None:
        self.store = SqliteStore(path, busy_timeout_ms=busy_timeout_ms)
        self.users = SqliteUserRepository(self.store)
        self.events = SqliteEventRepository(self.store)
        self.bookings = SqliteBookingRepository(self.store)
        self.ledger = SqliteLedgerRepository(self.store)
        self.reviews = SqliteReviewRepository(self.store)
        self.favorites = SqliteFavoriteRepository(self.store)
        self.audit = SqliteAuditRepository(self.store)
        self.idempotency = SqliteIdempotencyRepository(self.store)
        self.notifications = SqliteNotificationRepository(self.store)

    def health(self) -> None:
        self.store.ping()

    def transaction(self):
        return self.store.transaction()

    def close(self) -> None:
        self.store.close()
