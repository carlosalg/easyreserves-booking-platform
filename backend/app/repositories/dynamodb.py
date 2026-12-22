import time
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import uuid4

from app.core.datetime import utc_now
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


def _to_dynamo(value: Any) -> Any:
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, dict):
        return {key: _to_dynamo(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_to_dynamo(item) for item in value]
    return value


def _from_dynamo(value: Any) -> Any:
    if isinstance(value, Decimal):
        if value == value.to_integral_value():
            return int(value)
        return float(value)
    if isinstance(value, dict):
        return {key: _from_dynamo(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_from_dynamo(item) for item in value]
    return value


class DynamoTable:
    """Acceso centralizado a la tabla única de EasyReserves."""

    def __init__(self, table_name: str, region: str | None, endpoint_url: str | None) -> None:
        try:
            import boto3
            from boto3.dynamodb.conditions import Key
        except ImportError as error:
            raise PersistenceError(
                "boto3 no está instalado; no se puede usar DynamoDB"
            ) from error
        self._key = Key
        self._resource = boto3.resource(
            "dynamodb",
            region_name=region or None,
            endpoint_url=endpoint_url or None,
        )
        self._table = self._resource.Table(table_name)

    def build_item(
        self,
        pk: str,
        sk: str,
        entity_type: str,
        data: dict[str, Any],
        gsi1: tuple[str, str] | None = None,
        gsi2: tuple[str, str] | None = None,
        gsi3: tuple[str, str] | None = None,
    ) -> dict[str, Any]:
        item: dict[str, Any] = {
            "pk": pk,
            "sk": sk,
            "entity_type": entity_type,
            "data": _to_dynamo(data),
        }
        for name, pair in (("gsi1", gsi1), ("gsi2", gsi2), ("gsi3", gsi3)):
            if pair:
                item[f"{name}pk"], item[f"{name}sk"] = pair
        return item

    @staticmethod
    def _map_read_error(error: Exception, context: str) -> PersistenceError:
        try:
            from botocore.exceptions import ClientError
        except ImportError:
            ClientError = ()  # type: ignore[assignment,misc]
        if ClientError and isinstance(error, ClientError):
            code = error.response.get("Error", {}).get("Code", "")
            if code in {
                "ProvisionedThroughputExceededException",
                "ThrottlingException",
                "RequestLimitExceeded",
            }:
                mapped: PersistenceError = PersistenceBusyError(
                    "DynamoDB no pudo completar la lectura; reintenta."
                )
                mapped.__cause__ = error
                return mapped
        mapped = PersistenceError(f"No se pudo {context}")
        mapped.__cause__ = error
        return mapped

    def get(self, pk: str, sk: str) -> dict[str, Any] | None:
        try:
            # Lecturas por clave directa (usuario, reserva, evento,
            # idempotencia) deben ser fuertemente consistentes: una lectura
            # eventual justo después de una transacción puede omitir el
            # registro y provocar una operación duplicada.
            response = self._table.get_item(
                Key={"pk": pk, "sk": sk},
                ConsistentRead=True,
            )
        except Exception as error:  # boto3 expone errores variables por operación.
            raise self._map_read_error(error, "leer DynamoDB") from error
        item = response.get("Item")
        return _from_dynamo(item.get("data")) if item else None

    def put(
        self,
        pk: str,
        sk: str,
        entity_type: str,
        data: dict[str, Any],
        gsi1: tuple[str, str] | None = None,
        gsi2: tuple[str, str] | None = None,
        gsi3: tuple[str, str] | None = None,
    ) -> dict[str, Any]:
        item = self.build_item(pk, sk, entity_type, data, gsi1, gsi2, gsi3)
        try:
            self._table.put_item(Item=item)
        except Exception as error:
            raise PersistenceError("No se pudo guardar en DynamoDB") from error
        return data

    def delete(self, pk: str, sk: str) -> bool:
        try:
            response = self._table.delete_item(
                Key={"pk": pk, "sk": sk},
                ReturnValues="ALL_OLD",
            )
        except Exception as error:
            raise PersistenceError("No se pudo eliminar en DynamoDB") from error
        return "Attributes" in response

    def query(
        self,
        key_condition: Any,
        index_name: str | None = None,
        scan_forward: bool = True,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        kwargs: dict[str, Any] = {
            "KeyConditionExpression": key_condition,
            "ScanIndexForward": scan_forward,
        }
        if index_name:
            kwargs["IndexName"] = index_name
        if limit is not None:
            kwargs["Limit"] = limit
        items: list[dict[str, Any]] = []
        try:
            while True:
                response = self._table.query(**kwargs)
                items.extend(
                    _from_dynamo(item.get("data"))
                    for item in response.get("Items", [])
                )
                if limit is not None and len(items) >= limit:
                    return items[:limit]
                last_key = response.get("LastEvaluatedKey")
                if not last_key:
                    break
                kwargs["ExclusiveStartKey"] = last_key
        except Exception as error:
            raise self._map_read_error(error, "consultar DynamoDB") from error
        return items

    def ping(self) -> None:
        # DescribeTable no escribe y no usa Scan. La ruta de salud solo se
        # ejecuta cuando el proveedor DynamoDB está seleccionado.
        self._resource.meta.client.describe_table(TableName=self._table.name)

    def put_conditional(
        self,
        item: dict[str, Any],
        condition: str,
        names: dict[str, str] | None = None,
        values: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        kwargs: dict[str, Any] = {
            "Item": item,
            "ConditionExpression": condition,
        }
        if names:
            kwargs["ExpressionAttributeNames"] = names
        if values:
            kwargs["ExpressionAttributeValues"] = _to_dynamo(values)
        try:
            self._table.put_item(**kwargs)
        except Exception as error:
            try:
                from botocore.exceptions import ClientError
            except ImportError:
                ClientError = ()  # type: ignore[assignment,misc]
            if ClientError and isinstance(error, ClientError):
                code = error.response.get("Error", {}).get("Code", "")
                if code == "ConditionalCheckFailedException":
                    return None
            raise PersistenceError("No se pudo actualizar la notificación") from error
        return _from_dynamo(item.get("data"))

    def transact_write(
        self,
        operations: list[dict[str, Any]],
        client_request_token: str,
    ) -> None:
        # El token hace idempotente un reintento de la misma transacción; se
        # conserva ClientError para distinguir conflictos de errores de carga.
        self._resource.meta.client.transact_write_items(
            TransactItems=operations,
            ClientRequestToken=client_request_token,
        )


def _version_condition(expected: int) -> tuple[str, dict[str, str], dict[str, Any]]:
    return (
        "(#data.#version = :version OR "
        "(attribute_not_exists(#data.#version) AND :version = :zero))",
        {"#data": "data", "#version": "version"},
        {":version": expected, ":zero": 0},
    )


def _merge(
    names: dict[str, str] | None,
    values: dict[str, Any] | None,
    extra_names: dict[str, str],
    extra_values: dict[str, Any],
) -> tuple[dict[str, str], dict[str, Any]]:
    return ({**(names or {}), **extra_names}, {**(values or {}), **extra_values})


class DynamoTransaction:
    _MAX_OPERATIONS = 100

    def __init__(self, table: DynamoTable) -> None:
        self._table = table
        self._operations: list[dict[str, Any]] = []
        self._operation_keys: set[tuple[str, str]] = set()
        self._client_request_token = str(uuid4())

    def __enter__(self) -> "DynamoTransaction":
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        if exc_type is not None:
            return None
        self.commit()
        return None

    def _add_operation(self, operation: dict[str, Any], key: tuple[str, str]) -> None:
        """Registra una operación y rechaza dos escrituras sobre la misma clave.

        `TransactWriteItems` no permite modificar el mismo elemento dos veces
        en una transacción. La validación es local, antes de llamar a AWS, y
        convierte un error de diseño en un fallo determinista y comprobable.
        """

        if key in self._operation_keys:
            raise PersistenceError(
                "La transacción intenta modificar el mismo elemento más de una vez."
            )
        if len(self._operations) >= self._MAX_OPERATIONS:
            raise PersistenceError(
                "La transacción supera el máximo de 100 operaciones."
            )
        self._operation_keys.add(key)
        self._operations.append(operation)

    def _add_put(
        self,
        item: dict[str, Any],
        condition: str | None = None,
        names: dict[str, str] | None = None,
        values: dict[str, Any] | None = None,
    ) -> None:
        operation: dict[str, Any] = {"Put": {"Item": item}}
        if condition:
            operation["Put"]["ConditionExpression"] = condition
        if names:
            operation["Put"]["ExpressionAttributeNames"] = names
        if values:
            operation["Put"]["ExpressionAttributeValues"] = values
        self._add_operation(
            operation,
            (str(item.get("pk", "")), str(item.get("sk", ""))),
        )

    def _add_delete(
        self,
        key: dict[str, str],
        condition: str | None = None,
        names: dict[str, str] | None = None,
        values: dict[str, Any] | None = None,
    ) -> None:
        operation: dict[str, Any] = {"Delete": {"Key": key}}
        if condition:
            operation["Delete"]["ConditionExpression"] = condition
        if names:
            operation["Delete"]["ExpressionAttributeNames"] = names
        if values:
            operation["Delete"]["ExpressionAttributeValues"] = values
        self._add_operation(
            operation,
            (str(key.get("pk", "")), str(key.get("sk", ""))),
        )

    def get_user(self, user_id: str) -> dict[str, Any] | None:
        return self._table.get(f"USER#{user_id}", "PROFILE")

    def get_user_by_email(self, email: str) -> dict[str, Any] | None:
        lock = self._table.get(email_lock_key(email), "LOCK")
        if not lock or not isinstance(lock.get("user_id"), str):
            return None
        return self.get_user(lock["user_id"])

    def get_user_by_auth_subject(self, subject: str) -> dict[str, Any] | None:
        lock = self._table.get(auth_subject_lock_key(subject), "LOCK")
        if not lock or not isinstance(lock.get("user_id"), str):
            return None
        return self.get_user(lock["user_id"])

    def get_event(self, event_id: str) -> dict[str, Any] | None:
        return self._table.get(f"EVENT#{event_id}", "META")

    def get_booking(self, booking_id: str) -> dict[str, Any] | None:
        return self._table.get(f"BOOKING#{booking_id}", "META")

    def list_bookings_by_customer(self, customer_id: str) -> list[dict[str, Any]]:
        return self._table.query(
            self._table._key("gsi1pk").eq(f"CUSTOMER#{customer_id}"),
            index_name="GSI1",
            scan_forward=False,
        )

    def get_review(
        self, customer_id: str, event_id: str
    ) -> dict[str, Any] | None:
        return self._table.get(f"EVENT#{event_id}", f"REVIEW#{customer_id}")

    def get_favorite(
        self, customer_id: str, event_id: str
    ) -> dict[str, Any] | None:
        return self._table.get(f"CUSTOMER#{customer_id}", f"FAVORITE#{event_id}")

    def get_idempotency(
        self, owner_id: str, operation: str, key: str
    ) -> dict[str, Any] | None:
        record = self._table.get(
            f"IDEMPOTENCY#{owner_id}",
            f"{operation}#{key}",
        )
        if not record:
            return None
        if int(record.get("expires_at", 0)) <= int(utc_now().timestamp()):
            return None
        return record

    def put_user(
        self,
        item: dict[str, Any],
        *,
        expected_version: int | None,
        previous_email: str | None = None,
        previous_auth_subject: str | None = None,
    ) -> dict[str, Any]:
        data = dict(item)
        user_id = data["id"]
        data["version"] = 1 if expected_version is None else expected_version + 1
        email = normalize_email(data.get("email"))
        if email:
            data["email"] = email
        subject = data.get("auth_subject") or data.get("cognito_sub")
        if not isinstance(subject, str) or not subject:
            subject = None
        previous_email_key = (
            email_lock_key(previous_email) if previous_email else None
        )
        current_email_key = email_lock_key(email) if email else None
        previous_subject_key = (
            auth_subject_lock_key(previous_auth_subject)
            if previous_auth_subject
            else None
        )
        current_subject_key = (
            auth_subject_lock_key(subject) if subject else None
        )

        user_item = self._table.build_item(
            f"USER#{user_id}",
            "PROFILE",
            "USER",
            data,
            gsi1=(current_email_key or "", "USER") if email else None,
            gsi2=(current_subject_key, "USER") if subject else None,
            gsi3=("USERS", f"USER#{user_id}"),
        )
        if expected_version is None:
            self._add_put(user_item, "attribute_not_exists(pk)")
        else:
            expression, names, values = _version_condition(expected_version)
            self._add_put(
                user_item,
                f"attribute_exists(pk) AND {expression}",
                names,
                values,
            )

        owner_names = {"#data": "data", "#user_id": "user_id"}
        owner_values = {":user_id": user_id}
        owner_condition = (
            "attribute_not_exists(pk) OR #data.#user_id = :user_id"
        )

        if email:
            lock_item = self._table.build_item(
                current_email_key,
                "LOCK",
                "EMAIL_LOCK",
                {"user_id": user_id},
            )
            if expected_version is None:
                self._add_put(lock_item, "attribute_not_exists(pk)")
            else:
                if previous_email_key and previous_email_key != current_email_key:
                    self._add_delete(
                        {"pk": previous_email_key, "sk": "LOCK"},
                        owner_condition,
                        owner_names,
                        owner_values,
                    )
                self._add_put(
                    lock_item,
                    owner_condition,
                    owner_names,
                    owner_values,
                )
        elif expected_version is not None and previous_email_key:
            self._add_delete(
                {"pk": previous_email_key, "sk": "LOCK"},
                owner_condition,
                owner_names,
                owner_values,
            )

        if subject:
            auth_lock_item = self._table.build_item(
                current_subject_key,
                "LOCK",
                "AUTH_LOCK",
                {"user_id": user_id},
            )
            if expected_version is None:
                self._add_put(auth_lock_item, "attribute_not_exists(pk)")
            else:
                if (
                    previous_subject_key
                    and previous_subject_key != current_subject_key
                ):
                    self._add_delete(
                        {"pk": previous_subject_key, "sk": "LOCK"},
                        owner_condition,
                        owner_names,
                        owner_values,
                    )
                self._add_put(
                    auth_lock_item,
                    owner_condition,
                    owner_names,
                    owner_values,
                )
        elif expected_version is not None and previous_subject_key:
            self._add_delete(
                {"pk": previous_subject_key, "sk": "LOCK"},
                owner_condition,
                owner_names,
                owner_values,
            )
        return data

    def delete_user(self, user: dict[str, Any]) -> None:
        """Elimina el perfil y sus reservas de unicidad en una transacción."""

        user_id = user["id"]
        version = int(user.get("version", 0))
        expression, names, values = _version_condition(version)
        self._add_delete(
            {"pk": f"USER#{user_id}", "sk": "PROFILE"},
            f"attribute_exists(pk) AND {expression}",
            names,
            values,
        )
        email = normalize_email(user.get("email"))
        subject = user.get("auth_subject") or user.get("cognito_sub")
        owner_condition = (
            "attribute_not_exists(pk) OR #data.#user_id = :user_id"
        )
        owner_names = {"#data": "data", "#user_id": "user_id"}
        owner_values = {":user_id": user_id}
        if email:
            self._add_delete(
                {"pk": email_lock_key(email), "sk": "LOCK"},
                owner_condition,
                owner_names,
                owner_values,
            )
        if isinstance(subject, str) and subject:
            self._add_delete(
                {"pk": auth_subject_lock_key(subject), "sk": "LOCK"},
                owner_condition,
                owner_names,
                owner_values,
            )

    def put_event(
        self,
        item: dict[str, Any],
        *,
        expected_version: int | None,
        reservation_delta: int = 0,
    ) -> dict[str, Any]:
        data = dict(item)
        data["version"] = 1 if expected_version is None else expected_version + 1
        raw_date = data.get("date")
        date_value = raw_date.isoformat() if hasattr(raw_date, "isoformat") else str(raw_date)
        event_item = self._table.build_item(
            f"EVENT#{data['id']}",
            "META",
            "EVENT",
            data,
            gsi1=("EVENTS", f"DATE#{date_value}#{data['id']}"),
            gsi2=(f"COMPANY#{data['company_id']}", f"DATE#{date_value}#{data['id']}"),
        )
        if expected_version is None:
            self._add_put(event_item, "attribute_not_exists(pk)")
            return data

        expression, names, values = _version_condition(expected_version)
        condition = f"attribute_exists(pk) AND {expression}"
        if reservation_delta > 0:
            condition += " AND #data.#reserved + :delta <= #data.#capacity"
            names, values = _merge(
                names,
                values,
                {"#reserved": "reserved", "#capacity": "capacity"},
                {":delta": reservation_delta},
            )
        elif reservation_delta < 0:
            condition += " AND #data.#reserved >= :delta"
            names, values = _merge(
                names,
                values,
                {"#reserved": "reserved"},
                {":delta": abs(reservation_delta)},
            )
        self._add_put(event_item, condition, names, values)
        return data

    def put_booking(
        self,
        item: dict[str, Any],
        *,
        expected_version: int | None,
        expected_status: str | None = None,
    ) -> dict[str, Any]:
        data = dict(item)
        data["version"] = 1 if expected_version is None else expected_version + 1
        created = str(data.get("created_at"))
        booking_item = self._table.build_item(
            f"BOOKING#{data['id']}",
            "META",
            "BOOKING",
            data,
            gsi1=(
                f"CUSTOMER#{data['customer_id']}",
                f"CREATED#{created}#{data['id']}",
            ),
            gsi2=(
                f"COMPANY#{data['company_id']}",
                f"CREATED#{created}#{data['id']}",
            ),
            gsi3=(
                f"EVENT#{data['event_id']}",
                f"CREATED#{created}#{data['id']}",
            ),
        )
        if expected_version is None:
            self._add_put(booking_item, "attribute_not_exists(pk)")
            ticket_code = data.get("ticket_code")
            if ticket_code:
                ticket_item = self._table.build_item(
                    f"TICKET#{ticket_code}",
                    "LOCK",
                    "TICKET_LOCK",
                    {"booking_id": data["id"]},
                )
                self._add_put(ticket_item, "attribute_not_exists(pk)")
            return data

        expression, names, values = _version_condition(expected_version)
        condition = f"attribute_exists(pk) AND {expression}"
        if expected_status is not None:
            condition += " AND #data.#status = :expected_status"
            names, values = _merge(
                names,
                values,
                {"#status": "status"},
                {":expected_status": expected_status},
            )
        self._add_put(booking_item, condition, names, values)
        return data

    def put_ledger(self, item: dict[str, Any]) -> dict[str, Any]:
        data = dict(item)
        created = str(data.get("created_at"))
        ledger_item = self._table.build_item(
            f"EVENT#{data['event_id']}",
            f"LEDGER#{created}#{data['id']}",
            "LEDGER",
            data,
        )
        self._add_put(ledger_item, "attribute_not_exists(pk)")
        return data

    def put_review(self, item: dict[str, Any]) -> dict[str, Any]:
        data = dict(item)
        review_item = self._table.build_item(
            f"EVENT#{data['event_id']}",
            f"REVIEW#{data['customer_id']}",
            "REVIEW",
            data,
        )
        self._add_put(review_item, "attribute_not_exists(pk)")
        return data

    def put_favorite(self, item: dict[str, Any]) -> dict[str, Any]:
        data = dict(item)
        favorite_item = self._table.build_item(
            f"CUSTOMER#{data['customer_id']}",
            f"FAVORITE#{data['event_id']}",
            "FAVORITE",
            data,
        )
        self._add_put(favorite_item, "attribute_not_exists(pk)")
        return data

    def delete_favorite(self, customer_id: str, event_id: str) -> None:
        self._add_delete(
            {"pk": f"CUSTOMER#{customer_id}", "sk": f"FAVORITE#{event_id}"},
            "attribute_exists(pk)",
        )

    def put_idempotency(self, record: dict[str, Any]) -> dict[str, Any]:
        data = dict(record)
        now = int(utc_now().timestamp())
        item = self._table.build_item(
            f"IDEMPOTENCY#{data['owner_id']}",
            f"{data['operation']}#{data['key']}",
            "IDEMPOTENCY",
            data,
        )
        item["expires_at"] = int(data["expires_at"])
        self._add_put(
            item,
            "attribute_not_exists(pk) OR #expires_at <= :now",
            {"#expires_at": "expires_at"},
            {":now": now},
        )
        return data

    def put_notification(self, item: dict[str, Any]) -> dict[str, Any]:
        data = dict(item)
        due = None
        if data["status"] in {"PENDING", "RETRY"}:
            due = data["next_attempt_at"]
        elif data["status"] == "PROCESSING":
            due = data.get("lease_expires_at")
        notification_item = self._table.build_item(
            f"NOTIFICATION#{data['id']}",
            "META",
            "NOTIFICATION",
            data,
            gsi1=(
                ("NOTIFICATIONS", f"DUE#{due}#{data['id']}")
                if due
                else None
            ),
            gsi2=(
                f"NOTIFICATION_OWNER#{data['owner_id']}",
                f"{data['created_at']}#{data['id']}",
            ),
        )
        self._add_put(notification_item)
        return data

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
        audit_item = self._table.build_item(
            f"AUDIT#{entity_type}#{entity_id}",
            f"AUDIT#{entry['created_at']}#{entry['id']}",
            "AUDIT",
            entry,
        )
        self._add_put(audit_item, "attribute_not_exists(pk)")
        return entry

    def commit(self) -> None:
        if not self._operations:
            return
        from botocore.exceptions import ClientError

        for attempt in range(2):
            try:
                self._table.transact_write(
                    self._operations,
                    self._client_request_token,
                )
                return
            except ClientError as error:
                code = error.response.get("Error", {}).get("Code", "")
                if code == "TransactionCanceledException":
                    reasons = error.response.get("CancellationReasons", [])
                    reason_codes = {
                        reason.get("Code")
                        for reason in reasons
                        if isinstance(reason, dict)
                    }
                    if "ConditionalCheckFailed" in reason_codes:
                        raise PersistenceConflictError(
                            "La operación entra en conflicto con el estado actual."
                        ) from error
                    if reason_codes & {
                        "TransactionConflict",
                        "ProvisionedThroughputExceeded",
                        "ThrottlingError",
                    }:
                        if attempt == 0:
                            time.sleep(0.05)
                            continue
                        raise PersistenceBusyError(
                            "DynamoDB no pudo completar la transacción; reintenta."
                        ) from error
                    raise PersistenceError(
                        "DynamoDB canceló la transacción."
                    ) from error
                if code in {
                    "TransactionInProgressException",
                    "ProvisionedThroughputExceededException",
                    "ThrottlingException",
                    "RequestLimitExceeded",
                }:
                    if attempt == 0:
                        time.sleep(0.05)
                        continue
                    raise PersistenceBusyError(
                        "DynamoDB no pudo completar la transacción; reintenta."
                    ) from error
                raise PersistenceError("No se pudo confirmar la transacción.") from error
            except Exception as error:
                raise PersistenceError("No se pudo confirmar la transacción.") from error


class DynamoUserRepository:
    def __init__(self, table: DynamoTable) -> None:
        self._table = table

    def get(self, item_id: str) -> dict[str, Any] | None:
        return self._table.get(f"USER#{item_id}", "PROFILE")

    def put(self, item_id: str, item: dict[str, Any]) -> dict[str, Any]:
        current = self.get(item_id)
        if not isinstance(current, dict):
            current = None
        previous_email = None
        previous_auth_subject = None
        if current is not None:
            previous_email = current.get("email")
            previous_auth_subject = (
                current.get("auth_subject") or current.get("cognito_sub")
            )
        with DynamoTransaction(self._table) as tx:
            return tx.put_user(
                item,
                expected_version=(
                    int(current.get("version", 0)) if current else None
                ),
                previous_email=previous_email,
                previous_auth_subject=previous_auth_subject,
            )

    def delete(self, item_id: str) -> bool:
        current = self.get(item_id)
        if current is None:
            return False
        with DynamoTransaction(self._table) as tx:
            tx.delete_user(current)
        return True

    def get_by_email(self, email: str) -> dict[str, Any] | None:
        lock = self._table.get(email_lock_key(email), "LOCK")
        if not lock or not isinstance(lock.get("user_id"), str):
            return None
        return self.get(lock["user_id"])

    def get_by_auth_subject(self, subject: str) -> dict[str, Any] | None:
        lock = self._table.get(auth_subject_lock_key(subject), "LOCK")
        if not lock or not isinstance(lock.get("user_id"), str):
            return None
        return self.get(lock["user_id"])

    def list_all(self) -> list[dict[str, Any]]:
        return self._table.query(
            self._table._key("gsi3pk").eq("USERS"),
            index_name="GSI3",
        )

    def clear(self) -> None:
        raise PersistenceError("clear no está disponible para DynamoDB")


class DynamoEventRepository:
    def __init__(self, table: DynamoTable) -> None:
        self._table = table

    def get(self, item_id: str) -> dict[str, Any] | None:
        return self._table.get(f"EVENT#{item_id}", "META")

    def put(self, item_id: str, item: dict[str, Any]) -> dict[str, Any]:
        raw_date = item.get("date")
        date_value = raw_date.isoformat() if hasattr(raw_date, "isoformat") else str(raw_date)
        return self._table.put(
            f"EVENT#{item_id}",
            "META",
            "EVENT",
            item,
            gsi1=("EVENTS", f"DATE#{date_value}#{item_id}"),
            gsi2=(f"COMPANY#{item['company_id']}", f"DATE#{date_value}#{item_id}"),
        )

    def list_all(self) -> list[dict[str, Any]]:
        return self._table.query(
            self._table._key("gsi1pk").eq("EVENTS"),
            index_name="GSI1",
        )

    def list_by_company(self, company_id: str) -> list[dict[str, Any]]:
        return self._table.query(
            self._table._key("gsi2pk").eq(f"COMPANY#{company_id}"),
            index_name="GSI2",
        )

    def clear(self) -> None:
        raise PersistenceError("clear no está disponible para DynamoDB")


class DynamoBookingRepository:
    def __init__(self, table: DynamoTable) -> None:
        self._table = table

    def get(self, item_id: str) -> dict[str, Any] | None:
        return self._table.get(f"BOOKING#{item_id}", "META")

    def put(self, item_id: str, item: dict[str, Any]) -> dict[str, Any]:
        created = str(item.get("created_at"))
        return self._table.put(
            f"BOOKING#{item_id}",
            "META",
            "BOOKING",
            item,
            gsi1=(f"CUSTOMER#{item['customer_id']}", f"CREATED#{created}#{item_id}"),
            gsi2=(f"COMPANY#{item['company_id']}", f"CREATED#{created}#{item_id}"),
            gsi3=(f"EVENT#{item['event_id']}", f"CREATED#{created}#{item_id}"),
        )

    def list_by_customer(self, customer_id: str) -> list[dict[str, Any]]:
        return self._table.query(
            self._table._key("gsi1pk").eq(f"CUSTOMER#{customer_id}"),
            index_name="GSI1",
            scan_forward=False,
        )

    def list_by_company(self, company_id: str) -> list[dict[str, Any]]:
        return self._table.query(
            self._table._key("gsi2pk").eq(f"COMPANY#{company_id}"),
            index_name="GSI2",
            scan_forward=False,
        )

    def list_by_event(self, event_id: str) -> list[dict[str, Any]]:
        return self._table.query(
            self._table._key("gsi3pk").eq(f"EVENT#{event_id}"),
            index_name="GSI3",
            scan_forward=False,
        )

    def get_by_customer_event(
        self, customer_id: str, event_id: str
    ) -> dict[str, Any] | None:
        return next(
            (
                booking
                for booking in self.list_by_customer(customer_id)
                if booking.get("event_id") == event_id
                and booking.get("status") == "CONFIRMED"
            ),
            None,
        )

    def clear(self) -> None:
        raise PersistenceError("clear no está disponible para DynamoDB")


class DynamoLedgerRepository:
    def __init__(self, table: DynamoTable) -> None:
        self._table = table

    def get(self, item_id: str) -> dict[str, Any] | None:
        # El ledger se consulta por evento; no hay búsqueda directa por id en
        # las rutas actuales.
        return None

    def put(self, item_id: str, item: dict[str, Any]) -> dict[str, Any]:
        created = str(item.get("created_at"))
        return self._table.put(
            f"EVENT#{item['event_id']}",
            f"LEDGER#{created}#{item_id}",
            "LEDGER",
            item,
        )

    def list_by_event(self, event_id: str) -> list[dict[str, Any]]:
        return self._table.query(
            self._table._key("pk").eq(f"EVENT#{event_id}")
            & self._table._key("sk").begins_with("LEDGER#")
        )

    def list_by_event_ids(self, event_ids: set[str]) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        for event_id in event_ids:
            result.extend(self.list_by_event(event_id))
        return result

    def all(self) -> list[dict[str, Any]]:
        raise PersistenceError("all no está disponible para DynamoDB")

    def clear(self) -> None:
        raise PersistenceError("clear no está disponible para DynamoDB")


class DynamoReviewRepository:
    def __init__(self, table: DynamoTable) -> None:
        self._table = table

    def get(self, item_id: str) -> dict[str, Any] | None:
        return None

    def put(self, item_id: str, item: dict[str, Any]) -> dict[str, Any]:
        return self._table.put(
            f"EVENT#{item['event_id']}",
            f"REVIEW#{item['customer_id']}",
            "REVIEW",
            item,
        )

    def list_by_event(self, event_id: str) -> list[dict[str, Any]]:
        return self._table.query(
            self._table._key("pk").eq(f"EVENT#{event_id}")
            & self._table._key("sk").begins_with("REVIEW#")
        )

    def get_by_customer_event(
        self, customer_id: str, event_id: str
    ) -> dict[str, Any] | None:
        return self._table.get(f"EVENT#{event_id}", f"REVIEW#{customer_id}")

    def clear(self) -> None:
        raise PersistenceError("clear no está disponible para DynamoDB")


class DynamoFavoriteRepository:
    def __init__(self, table: DynamoTable) -> None:
        self._table = table

    def get(self, item_id: str) -> dict[str, Any] | None:
        return None

    def put(self, item_id: str, item: dict[str, Any]) -> dict[str, Any]:
        return self._table.put(
            f"CUSTOMER#{item['customer_id']}",
            f"FAVORITE#{item['event_id']}",
            "FAVORITE",
            item,
        )

    def list_by_customer(self, customer_id: str) -> list[dict[str, Any]]:
        return self._table.query(
            self._table._key("pk").eq(f"CUSTOMER#{customer_id}")
            & self._table._key("sk").begins_with("FAVORITE#")
        )

    def get_by_customer_event(
        self, customer_id: str, event_id: str
    ) -> dict[str, Any] | None:
        return self._table.get(f"CUSTOMER#{customer_id}", f"FAVORITE#{event_id}")

    def delete_by_customer_event(self, customer_id: str, event_id: str) -> bool:
        return self._table.delete(f"CUSTOMER#{customer_id}", f"FAVORITE#{event_id}")

    def clear(self) -> None:
        raise PersistenceError("clear no está disponible para DynamoDB")


class DynamoAuditRepository:
    def __init__(self, table: DynamoTable) -> None:
        self._table = table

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
        self._table.put(
            f"AUDIT#{entity_type}#{entity_id}",
            f"AUDIT#{entry['created_at']}#{entry['id']}",
            "AUDIT",
            entry,
        )
        return entry

    def list_by_entity(
        self, entity_type: str, entity_id: str
    ) -> list[dict[str, Any]]:
        return self._table.query(
            self._table._key("pk").eq(f"AUDIT#{entity_type}#{entity_id}")
            & self._table._key("sk").begins_with("AUDIT#")
        )

    def clear(self) -> None:
        raise PersistenceError("clear no está disponible para DynamoDB")


class DynamoIdempotencyRepository:
    def __init__(self, table: DynamoTable) -> None:
        self._table = table

    def get(
        self, owner_id: str, operation: str, key: str
    ) -> dict[str, Any] | None:
        record = self._table.get(
            f"IDEMPOTENCY#{owner_id}",
            f"{operation}#{key}",
        )
        if not record:
            return None
        if int(record.get("expires_at", 0)) <= int(utc_now().timestamp()):
            return None
        return record

    def clear(self) -> None:
        raise PersistenceError("clear no está disponible para DynamoDB")


class DynamoNotificationRepository:
    def __init__(self, table: DynamoTable) -> None:
        self._table = table

    @staticmethod
    def _condition(item: dict[str, Any]) -> tuple[str, dict[str, str], dict[str, Any]]:
        return (
            "attribute_exists(pk) AND #data.#version = :version "
            "AND #data.#status = :status",
            {"#data": "data", "#version": "version", "#status": "status"},
            {":version": int(item["version"]), ":status": item["status"]},
        )

    def _build(self, data: dict[str, Any]) -> dict[str, Any]:
        due = None
        if data["status"] in {"PENDING", "RETRY"}:
            due = data["next_attempt_at"]
        elif data["status"] == "PROCESSING":
            due = data.get("lease_expires_at")
        return self._table.build_item(
            f"NOTIFICATION#{data['id']}",
            "META",
            "NOTIFICATION",
            data,
            gsi1=(
                ("NOTIFICATIONS", f"DUE#{due}#{data['id']}")
                if due
                else None
            ),
            gsi2=(
                f"NOTIFICATION_OWNER#{data['owner_id']}",
                f"{data['created_at']}#{data['id']}",
            ),
        )

    def get(self, notification_id: str) -> dict[str, Any] | None:
        return self._table.get(f"NOTIFICATION#{notification_id}", "META")

    def list_due(self, now: str, limit: int) -> list[dict[str, Any]]:
        return self._table.query(
            (self._table._key("gsi1pk").eq("NOTIFICATIONS"))
            & (self._table._key("gsi1sk").lte(f"DUE#{now}#\uffff")),
            index_name="GSI1",
            limit=limit,
        )

    def list_for_owner(self, owner_id: str, limit: int) -> list[dict[str, Any]]:
        return self._table.query(
            self._table._key("gsi2pk").eq(f"NOTIFICATION_OWNER#{owner_id}"),
            index_name="GSI2",
            scan_forward=False,
            limit=limit,
        )

    def claim(
        self, notification_id: str, now: str, lease_until: str
    ) -> dict[str, Any] | None:
        item = self.get(notification_id)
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
        condition, names, values = self._condition(item)
        if attempts >= int(item["max_attempts"]):
            failed = dict(item)
            failed.update(
                status="FAILED",
                last_error="Se agotaron los intentos antes de reclamar.",
                lease_expires_at=None,
                updated_at=now,
                version=int(item["version"]) + 1,
            )
            self._table.put_conditional(
                self._build(failed), condition, names, values
            )
            return None
        claimed = dict(item)
        claimed.update(
            status="PROCESSING",
            attempts=attempts + 1,
            lease_expires_at=lease_until,
            next_attempt_at=now,
            updated_at=now,
            version=int(item["version"]) + 1,
        )
        updated = self._table.put_conditional(
            self._build(claimed), condition, names, values
        )
        return claimed if updated is not None else None

    def mark_sent(
        self,
        notification_id: str,
        expected_version: int,
        sent_at: str,
        provider_message_id: str | None,
    ) -> dict[str, Any] | None:
        item = self.get(notification_id)
        if (
            item is None
            or item["status"] != "PROCESSING"
            or int(item["version"]) != expected_version
        ):
            return None
        data = dict(item)
        data.update(
            status="SENT",
            sent_at=sent_at,
            provider_message_id=provider_message_id,
            last_error=None,
            lease_expires_at=None,
            updated_at=utc_now().isoformat(),
            version=expected_version + 1,
        )
        condition, names, values = self._condition(item)
        updated = self._table.put_conditional(
            self._build(data), condition, names, values
        )
        return data if updated is not None else None

    def mark_retry(
        self,
        notification_id: str,
        expected_version: int,
        error: str,
        next_attempt_at: str,
    ) -> dict[str, Any] | None:
        item = self.get(notification_id)
        if (
            item is None
            or item["status"] != "PROCESSING"
            or int(item["version"]) != expected_version
        ):
            return None
        data = dict(item)
        if int(item["attempts"]) >= int(item["max_attempts"]):
            data.update(status="FAILED", last_error=error, sent_at=None)
        else:
            data.update(
                status="RETRY",
                last_error=error,
                sent_at=None,
                next_attempt_at=next_attempt_at,
            )
        data.update(
            lease_expires_at=None,
            updated_at=utc_now().isoformat(),
            version=expected_version + 1,
        )
        condition, names, values = self._condition(item)
        updated = self._table.put_conditional(
            self._build(data), condition, names, values
        )
        return data if updated is not None else None

    def mark_failed(
        self, notification_id: str, expected_version: int, error: str
    ) -> dict[str, Any] | None:
        item = self.get(notification_id)
        if (
            item is None
            or item["status"] != "PROCESSING"
            or int(item["version"]) != expected_version
        ):
            return None
        data = dict(item)
        data.update(
            status="FAILED",
            last_error=error,
            sent_at=None,
            lease_expires_at=None,
            updated_at=utc_now().isoformat(),
            version=expected_version + 1,
        )
        condition, names, values = self._condition(item)
        updated = self._table.put_conditional(
            self._build(data), condition, names, values
        )
        return data if updated is not None else None

    def clear(self) -> None:
        raise PersistenceError("clear no está disponible para DynamoDB")


class DynamoRepositories:
    def __init__(self, table_name: str, region: str, endpoint_url: str | None) -> None:
        table = DynamoTable(table_name, region, endpoint_url)
        self._table = table
        self.users = DynamoUserRepository(table)
        self.events = DynamoEventRepository(table)
        self.bookings = DynamoBookingRepository(table)
        self.ledger = DynamoLedgerRepository(table)
        self.reviews = DynamoReviewRepository(table)
        self.favorites = DynamoFavoriteRepository(table)
        self.audit = DynamoAuditRepository(table)
        self.idempotency = DynamoIdempotencyRepository(table)
        self.notifications = DynamoNotificationRepository(table)

    def health(self) -> None:
        self._table.ping()

    def transaction(self):
        return DynamoTransaction(self._table)
