import copy
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest
from botocore.exceptions import ClientError

from app.repositories.base import PersistenceConflictError, PersistenceError
from app.repositories.dynamodb import DynamoTransaction, DynamoUserRepository


def user_record(user_id: str, email: str, subject: str, **extra) -> dict:
    record = {
        "id": user_id,
        "email": email,
        "auth_subject": subject,
        "auth_provider": "cognito",
        "cognito_sub": subject,
        "role": "CLIENT",
        **extra,
    }
    return record


class FakeTransactionalTable:
    """Tabla mínima que aplica condiciones de usuario y escrituras atómicas."""

    def __init__(self) -> None:
        self.store: dict[tuple[str, str], dict] = {}
        self.tokens: list[str] = []
        self._lock = threading.Lock()

    def build_item(
        self,
        pk,
        sk,
        entity_type,
        data,
        gsi1=None,
        gsi2=None,
        gsi3=None,
    ):
        item = {
            "pk": pk,
            "sk": sk,
            "entity_type": entity_type,
            "data": data,
        }
        for name, pair in (("gsi1", gsi1), ("gsi2", gsi2), ("gsi3", gsi3)):
            if pair:
                item[f"{name}pk"], item[f"{name}sk"] = pair
        return item

    def get(self, pk: str, sk: str):
        with self._lock:
            item = self.store.get((pk, sk))
            if item is None:
                return None
            return copy.deepcopy(item["data"])

    @staticmethod
    def _operation_parts(operation: dict):
        if "Put" in operation:
            body = operation["Put"]
            item = body["Item"]
            return body, item["pk"], item["sk"]
        body = operation["Delete"]
        key = body["Key"]
        return body, key["pk"], key["sk"]

    @staticmethod
    def _condition_holds(
        condition: str | None,
        values: dict,
        existing: dict | None,
    ) -> bool:
        if condition is None:
            return True
        if condition == "attribute_not_exists(pk)":
            return existing is None
        if condition == "attribute_exists(pk)":
            return existing is not None
        if condition.startswith(
            "attribute_not_exists(pk) OR #data.#user_id = :user_id"
        ):
            if existing is None:
                return True
            return existing.get("data", {}).get("user_id") == values.get(":user_id")
        if condition.startswith("attribute_exists(pk) AND"):
            if existing is None:
                return False
            data = existing.get("data", {})
            if "#data.#version" in condition:
                if int(data.get("version", 0)) != int(values.get(":version", -1)):
                    return False
            if "#data.#status" in condition:
                if data.get("status") != values.get(":expected_status"):
                    return False
            return True
        raise AssertionError(f"Condición no soportada por el doble: {condition}")

    def transact_write(self, operations: list[dict], client_request_token: str):
        with self._lock:
            self.tokens.append(client_request_token)
            reasons = []
            for operation in operations:
                body, pk, sk = self._operation_parts(operation)
                existing = self.store.get((pk, sk))
                if self._condition_holds(
                    body.get("ConditionExpression"),
                    body.get("ExpressionAttributeValues", {}),
                    existing,
                ):
                    reasons.append({"Code": "None"})
                else:
                    reasons.append({"Code": "ConditionalCheckFailed"})

            if any(reason["Code"] != "None" for reason in reasons):
                raise ClientError(
                    {
                        "Error": {
                            "Code": "TransactionCanceledException",
                            "Message": "condición incumplida",
                        },
                        "CancellationReasons": reasons,
                    },
                    "TransactWriteItems",
                )

            for operation in operations:
                if "Put" in operation:
                    item = operation["Put"]["Item"]
                    self.store[(item["pk"], item["sk"])] = copy.deepcopy(item)
                else:
                    key = operation["Delete"]["Key"]
                    self.store.pop((key["pk"], key["sk"]), None)


def keys_of(transaction: DynamoTransaction) -> list[tuple[str, str]]:
    keys = []
    for operation in transaction._operations:
        if "Put" in operation:
            item = operation["Put"]["Item"]
            keys.append((item["pk"], item["sk"]))
        else:
            key = operation["Delete"]["Key"]
            keys.append((key["pk"], key["sk"]))
    return keys


def create_user(table: FakeTransactionalTable, record: dict) -> None:
    with DynamoTransaction(table) as transaction:
        transaction.put_user(record, expected_version=None)


def test_user_update_without_identity_changes_does_not_duplicate_items():
    table = FakeTransactionalTable()
    record = user_record("user-1", "same@example.com", "subject-1")
    create_user(table, record)
    current = table.get("USER#user-1", "PROFILE")

    transaction = DynamoTransaction(table)
    updated = dict(current, name="Nombre nuevo")
    transaction.put_user(
        updated,
        expected_version=int(current["version"]),
        previous_email="same@example.com",
        previous_auth_subject="subject-1",
    )

    keys = keys_of(transaction)
    assert len(keys) == 3
    assert len(set(keys)) == 3
    assert all("Put" in operation for operation in transaction._operations)

    transaction.commit()
    stored = table.get("USER#user-1", "PROFILE")
    assert stored["name"] == "Nombre nuevo"
    assert table.get("EMAIL#same@example.com", "LOCK")["user_id"] == "user-1"
    assert table.get("AUTH#subject-1", "LOCK")["user_id"] == "user-1"


def test_email_and_subject_changes_use_distinct_delete_and_put_keys():
    table = FakeTransactionalTable()
    create_user(table, user_record("user-1", "old@example.com", "old-subject"))
    current = table.get("USER#user-1", "PROFILE")

    email_change = DynamoTransaction(table)
    email_change.put_user(
        dict(current, email="new@example.com"),
        expected_version=int(current["version"]),
        previous_email="old@example.com",
        previous_auth_subject="old-subject",
    )
    email_keys = keys_of(email_change)
    assert len(email_keys) == len(set(email_keys)) == 4
    assert ("EMAIL#old@example.com", "LOCK") in email_keys
    assert ("EMAIL#new@example.com", "LOCK") in email_keys

    subject_change = DynamoTransaction(table)
    subject_change.put_user(
        dict(current, auth_subject="new-subject"),
        expected_version=int(current["version"]),
        previous_email="old@example.com",
        previous_auth_subject="old-subject",
    )
    subject_keys = keys_of(subject_change)
    assert len(subject_keys) == len(set(subject_keys)) == 4
    assert ("AUTH#old-subject", "LOCK") in subject_keys
    assert ("AUTH#new-subject", "LOCK") in subject_keys

    both = DynamoTransaction(table)
    both.put_user(
        dict(current, email="new@example.com", auth_subject="new-subject"),
        expected_version=int(current["version"]),
        previous_email="old@example.com",
        previous_auth_subject="old-subject",
    )
    both_keys = keys_of(both)
    assert len(both_keys) == len(set(both_keys)) == 5


def test_delete_user_removes_profile_and_both_locks_once():
    table = FakeTransactionalTable()
    create_user(table, user_record("user-1", "delete@example.com", "delete-subject"))
    current = table.get("USER#user-1", "PROFILE")

    transaction = DynamoTransaction(table)
    transaction.delete_user(current)
    keys = keys_of(transaction)

    assert len(keys) == len(set(keys)) == 3
    assert set(keys) == {
        ("USER#user-1", "PROFILE"),
        ("EMAIL#delete@example.com", "LOCK"),
        ("AUTH#delete-subject", "LOCK"),
    }
    assert all("Delete" in operation for operation in transaction._operations)

    transaction.commit()
    assert table.get("USER#user-1", "PROFILE") is None
    assert table.get("EMAIL#delete@example.com", "LOCK") is None
    assert table.get("AUTH#delete-subject", "LOCK") is None


def test_transaction_rejects_the_same_item_twice_before_aws():
    table = FakeTransactionalTable()
    transaction = DynamoTransaction(table)
    record = user_record("user-1", "same@example.com", "subject-1")

    transaction.put_user(record, expected_version=None)
    with pytest.raises(PersistenceError):
        transaction.put_user(record, expected_version=None)

    assert table.tokens == []


def test_stale_user_version_does_not_overwrite_the_newer_update():
    table = FakeTransactionalTable()
    create_user(table, user_record("user-1", "old@example.com", "subject-1"))
    stale = table.get("USER#user-1", "PROFILE")

    with DynamoTransaction(table) as first:
        current = first.get_user("user-1")
        current["name"] = "Primera actualización"
        first.put_user(
            current,
            expected_version=int(current["version"]),
            previous_email="old@example.com",
            previous_auth_subject="subject-1",
        )

    with pytest.raises(PersistenceConflictError):
        with DynamoTransaction(table) as second:
            stale["name"] = "Actualización obsoleta"
            second.put_user(
                stale,
                expected_version=int(stale["version"]),
                previous_email="old@example.com",
                previous_auth_subject="subject-1",
            )

    stored = table.get("USER#user-1", "PROFILE")
    assert stored["name"] == "Primera actualización"
    assert stored["version"] == 2


def test_legacy_user_without_version_is_migrated_once_and_rejects_a_stale_write():
    table = FakeTransactionalTable()
    table.store[("USER#legacy", "PROFILE")] = table.build_item(
        "USER#legacy",
        "PROFILE",
        "USER",
        {
            "id": "legacy",
            "email": "legacy@example.com",
            "auth_subject": "legacy-subject",
            "role": "CLIENT",
        },
    )
    table.store[("EMAIL#legacy@example.com", "LOCK")] = table.build_item(
        "EMAIL#legacy@example.com",
        "LOCK",
        "EMAIL_LOCK",
        {"user_id": "legacy"},
    )
    table.store[("AUTH#legacy-subject", "LOCK")] = table.build_item(
        "AUTH#legacy-subject",
        "LOCK",
        "AUTH_LOCK",
        {"user_id": "legacy"},
    )
    stale = table.get("USER#legacy", "PROFILE")
    stale["name"] = "Migrado"

    with DynamoTransaction(table) as transaction:
        transaction.put_user(
            stale,
            expected_version=0,
            previous_email="legacy@example.com",
            previous_auth_subject="legacy-subject",
        )

    assert table.get("USER#legacy", "PROFILE")["version"] == 1

    with pytest.raises(PersistenceConflictError):
        with DynamoTransaction(table) as transaction:
            transaction.put_user(
                stale,
                expected_version=0,
                previous_email="legacy@example.com",
                previous_auth_subject="legacy-subject",
            )


def test_concurrent_updates_of_the_same_user_have_one_winner():
    table = FakeTransactionalTable()
    create_user(table, user_record("user-1", "old@example.com", "subject-1"))
    stale = table.get("USER#user-1", "PROFILE")
    barrier = threading.Barrier(2)

    def update(name: str, email: str) -> str:
        barrier.wait()
        snapshot = copy.deepcopy(stale)
        snapshot.update(name=name, email=email)
        try:
            with DynamoTransaction(table) as transaction:
                transaction.put_user(
                    snapshot,
                    expected_version=int(stale["version"]),
                    previous_email="old@example.com",
                    previous_auth_subject="subject-1",
                )
            return "ok"
        except PersistenceConflictError:
            return "conflict"

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(
            pool.map(
                update,
                ("Uno", "Dos"),
                ("one@example.com", "two@example.com"),
            )
        )

    assert sorted(results) == ["conflict", "ok"]
    stored = table.get("USER#user-1", "PROFILE")
    assert stored["version"] == 2
    assert stored["email"] in {"one@example.com", "two@example.com"}
    assert table.get("EMAIL#old@example.com", "LOCK") is None
    assert (
        table.get(f"EMAIL#{stored['email']}", "LOCK")["user_id"] == "user-1"
    )


def test_two_users_cannot_claim_the_same_email():
    table = FakeTransactionalTable()
    barrier = threading.Barrier(2)

    def create(user_id: str, subject: str) -> str:
        barrier.wait()
        try:
            with DynamoTransaction(table) as transaction:
                transaction.put_user(
                    user_record(user_id, "shared@example.com", subject),
                    expected_version=None,
                )
            return "ok"
        except PersistenceConflictError:
            return "conflict"

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(
            pool.map(
                create,
                ("user-1", "user-2"),
                ("subject-1", "subject-2"),
            )
        )

    assert sorted(results) == ["conflict", "ok"]
    profiles = [
        key for key in table.store if key[0].startswith("USER#") and key[1] == "PROFILE"
    ]
    assert len(profiles) == 1
    email_locks = [
        key for key in table.store if key[0].startswith("EMAIL#") and key[1] == "LOCK"
    ]
    auth_locks = [
        key for key in table.store if key[0].startswith("AUTH#") and key[1] == "LOCK"
    ]
    assert len(email_locks) == 1
    assert len(auth_locks) == 1
    lock = table.get("EMAIL#shared@example.com", "LOCK")
    assert lock["user_id"] in {"user-1", "user-2"}


def test_two_users_cannot_claim_the_same_auth_subject():
    table = FakeTransactionalTable()
    barrier = threading.Barrier(2)

    def create(user_id: str, email: str) -> str:
        barrier.wait()
        try:
            with DynamoTransaction(table) as transaction:
                transaction.put_user(
                    user_record(user_id, email, "shared-subject"),
                    expected_version=None,
                )
            return "ok"
        except PersistenceConflictError:
            return "conflict"

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(
            pool.map(
                create,
                ("user-1", "user-2"),
                ("one@example.com", "two@example.com"),
            )
        )

    assert sorted(results) == ["conflict", "ok"]
    profiles = [
        key for key in table.store if key[0].startswith("USER#") and key[1] == "PROFILE"
    ]
    assert len(profiles) == 1
    email_locks = [
        key for key in table.store if key[0].startswith("EMAIL#") and key[1] == "LOCK"
    ]
    auth_locks = [
        key for key in table.store if key[0].startswith("AUTH#") and key[1] == "LOCK"
    ]
    assert len(email_locks) == 1
    assert len(auth_locks) == 1
    lock = table.get("AUTH#shared-subject", "LOCK")
    assert lock["user_id"] in {"user-1", "user-2"}


def test_email_change_releases_the_old_lock_and_keeps_the_new_one():
    table = FakeTransactionalTable()
    repository = DynamoUserRepository(table)
    repository.put("user-1", user_record("user-1", "old@example.com", "subject-1"))

    current = repository.get("user-1")
    repository.put(
        "user-1",
        dict(current, email="new@example.com"),
    )

    assert repository.get_by_email("old@example.com") is None
    assert repository.get_by_email("new@example.com")["id"] == "user-1"
    assert table.get("AUTH#subject-1", "LOCK")["user_id"] == "user-1"

    assert repository.delete("user-1") is True
    assert repository.get("user-1") is None
    assert table.get("EMAIL#new@example.com", "LOCK") is None
    assert table.get("AUTH#subject-1", "LOCK") is None


def test_subject_change_releases_the_old_auth_lock():
    table = FakeTransactionalTable()
    repository = DynamoUserRepository(table)
    repository.put("user-1", user_record("user-1", "user@example.com", "old-subject"))

    current = repository.get("user-1")
    repository.put(
        "user-1",
        dict(
            current,
            auth_subject="new-subject",
            cognito_sub="new-subject",
        ),
    )

    assert repository.get_by_auth_subject("old-subject") is None
    assert repository.get_by_auth_subject("new-subject")["id"] == "user-1"
    assert table.get("EMAIL#user@example.com", "LOCK")["user_id"] == "user-1"


def test_transaction_conflict_retries_with_the_same_request_token(monkeypatch):
    class RetryTable(FakeTransactionalTable):
        def __init__(self) -> None:
            super().__init__()
            self.failed = False

        def transact_write(self, operations, client_request_token):
            if not self.failed:
                self.failed = True
                self.tokens.append(client_request_token)
                raise ClientError(
                    {
                        "Error": {"Code": "TransactionCanceledException"},
                        "CancellationReasons": [{"Code": "TransactionConflict"}],
                    },
                    "TransactWriteItems",
                )
            return super().transact_write(operations, client_request_token)

    monkeypatch.setattr(
        "app.repositories.dynamodb.time.sleep",
        lambda _seconds: None,
    )
    table = RetryTable()

    create_user(table, user_record("user-1", "retry@example.com", "subject-1"))

    assert len(table.tokens) == 2
    assert table.tokens[0] == table.tokens[1]
    assert table.get("EMAIL#retry@example.com", "LOCK")["user_id"] == "user-1"
