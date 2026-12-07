from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import MagicMock

import pytest

from app.core.config import Settings
from app.repositories.dynamodb import (
    DynamoBookingRepository,
    DynamoEventRepository,
    DynamoTransaction,
    DynamoUserRepository,
    _from_dynamo,
    _to_dynamo,
)
from app.repositories.sqlite import SqliteRepositories


def user_record(user_id: str, email: str, subject: str) -> dict:
    return {
        "id": user_id,
        "auth_subject": subject,
        "auth_provider": "local",
        "cognito_sub": None,
        "name": f"Usuario {user_id}",
        "email": email,
        "role": "CLIENT",
        "country": "Colombia",
        "department": "Valle del Cauca",
        "city": "Cali",
        "zone": None,
        "bio": "",
        "avatar": None,
        "show_activity": True,
        "currency": "COP",
    }


def event_record(event_id: str, company_id: str) -> dict:
    return {
        "id": event_id,
        "company_id": company_id,
        "title": "Evento persistente",
        "category": "Cultura",
        "date": datetime(2027, 1, 10, 19, 0, tzinfo=timezone.utc),
        "city": "Cali",
        "price": 50000,
        "currency": "COP",
        "capacity": 20,
        "reserved": 0,
        "status": "PUBLISHED",
        "created_at": "2026-12-05T00:00:00+00:00",
    }


def booking_record(booking_id: str, event_id: str, customer_id: str, company_id: str) -> dict:
    return {
        "id": booking_id,
        "ticket_code": "ER-TEST",
        "event_id": event_id,
        "customer_id": customer_id,
        "company_id": company_id,
        "quantity": 1,
        "kind": "INDIVIDUAL",
        "status": "CONFIRMED",
        "total": 50000,
        "created_at": "2026-12-05T00:00:00+00:00",
    }


def test_sqlite_crud_and_relationships(tmp_path):
    repos = SqliteRepositories(str(tmp_path / "easyreserves.sqlite3"))
    repos.users.put(
        "client-1",
        user_record("client-1", "cliente@example.com", "local-client"),
    )
    repos.users.put(
        "company-1",
        {**user_record("company-1", "empresa@example.com", "local-company"), "role": "COMPANY"},
    )
    repos.events.put("event-1", event_record("event-1", "company-1"))
    repos.bookings.put(
        "booking-1",
        booking_record("booking-1", "event-1", "client-1", "company-1"),
    )
    repos.ledger.put(
        "ledger-1",
        {
            "id": "ledger-1",
            "event_id": "event-1",
            "booking_id": "booking-1",
            "type": "SALE",
            "amount": 50000,
            "created_at": "2026-12-05T00:00:00+00:00",
        },
    )
    repos.reviews.put(
        "review-1",
        {
            "id": "review-1",
            "event_id": "event-1",
            "customer_id": "client-1",
            "stars": 5,
            "comment": "Bien",
            "created_at": "2026-12-05T00:00:00+00:00",
        },
    )
    repos.favorites.put(
        "favorite-1",
        {
            "id": "favorite-1",
            "event_id": "event-1",
            "customer_id": "client-1",
            "created_at": "2026-12-05T00:00:00+00:00",
        },
    )

    assert repos.users.get("client-1")["email"] == "cliente@example.com"
    assert repos.users.get_by_email("CLIENTE@example.com")["id"] == "client-1"
    assert repos.users.get_by_auth_subject("local-client")["id"] == "client-1"
    assert repos.events.list_by_company("company-1")[0]["id"] == "event-1"
    assert repos.bookings.list_by_customer("client-1")[0]["id"] == "booking-1"
    assert repos.bookings.list_by_company("company-1")[0]["id"] == "booking-1"
    assert repos.bookings.list_by_event("event-1")[0]["id"] == "booking-1"
    assert repos.ledger.list_by_event("event-1")[0]["id"] == "ledger-1"
    assert repos.reviews.list_by_event("event-1")[0]["id"] == "review-1"
    assert repos.reviews.get_by_customer_event("client-1", "event-1")["id"] == "review-1"
    assert repos.favorites.get_by_customer_event("client-1", "event-1")["id"] == "favorite-1"
    assert repos.favorites.delete_by_customer_event("client-1", "event-1") is True
    assert repos.favorites.get_by_customer_event("client-1", "event-1") is None
    repos.close()


def test_sqlite_persists_after_reopening_the_file(tmp_path):
    path = str(tmp_path / "persistent.sqlite3")
    first = SqliteRepositories(path)
    first.users.put(
        "client-1",
        user_record("client-1", "cliente@example.com", "local-client"),
    )
    first.close()

    second = SqliteRepositories(path)
    restored = second.users.get("client-1")
    assert restored is not None
    assert restored["email"] == "cliente@example.com"
    second.close()


def test_sqlite_clear_is_scoped_to_the_collection(tmp_path):
    repos = SqliteRepositories(str(tmp_path / "clear.sqlite3"))
    repos.users.put("u1", user_record("u1", "u1@example.com", "local-u1"))
    repos.events.put("e1", event_record("e1", "company-1"))
    repos.users.clear()
    assert repos.users.get("u1") is None
    assert repos.events.get("e1") is not None
    repos.close()


def test_audit_records_are_persisted(tmp_path):
    repos = SqliteRepositories(str(tmp_path / "audit.sqlite3"))
    entry = repos.audit.record("BOOKING", "b1", "BOOKING_CREATED", "u1")
    assert entry["id"]
    assert repos.audit.list_by_entity("BOOKING", "b1")[0]["action"] == "BOOKING_CREATED"
    repos.close()


def test_dynamo_safe_serialization_round_trip():
    original = {
        "price": 12.5,
        "capacity": 20,
        "date": datetime(2027, 1, 10, tzinfo=timezone.utc),
        "empty": None,
    }
    converted = _to_dynamo(original)
    assert isinstance(converted["price"], Decimal)
    restored = _from_dynamo(converted)
    assert restored["price"] == 12.5
    assert restored["capacity"] == 20
    assert restored["date"] == "2027-01-10T00:00:00+00:00"
    assert restored["empty"] is None


def test_dynamodb_user_write_uses_transactional_unique_locks():
    table = MagicMock()

    def build_item(pk, sk, entity_type, data, gsi1=None, gsi2=None, gsi3=None):
        item = {"pk": pk, "sk": sk, "entity_type": entity_type, "data": data}
        if gsi1:
            item["gsi1pk"], item["gsi1sk"] = gsi1
        if gsi2:
            item["gsi2pk"], item["gsi2sk"] = gsi2
        if gsi3:
            item["gsi3pk"], item["gsi3sk"] = gsi3
        return item

    table.build_item.side_effect = build_item

    DynamoUserRepository(table).put(
        "user-1",
        user_record("user-1", "User@Example.com", "local-user"),
    )

    operations = table.transact_write.call_args.args[0]
    puts = [operation["Put"] for operation in operations if "Put" in operation]
    items = {put["Item"]["pk"]: put["Item"] for put in puts}

    assert items["USER#user-1"]["gsi1pk"] == "EMAIL#user@example.com"
    assert items["USER#user-1"]["gsi2pk"] == "AUTH#local-user"
    assert items["USER#user-1"]["gsi3pk"] == "USERS"
    assert items["EMAIL#user@example.com"]["sk"] == "LOCK"
    assert items["AUTH#local-user"]["sk"] == "LOCK"
    assert items["EMAIL#user@example.com"]["data"]["user_id"] == "user-1"
    assert items["AUTH#local-user"]["data"]["user_id"] == "user-1"
    assert all(
        put["ConditionExpression"] == "attribute_not_exists(pk)"
        for put in puts
        if put["Item"]["pk"] in {
            "USER#user-1",
            "EMAIL#user@example.com",
            "AUTH#local-user",
        }
    )


def test_dynamodb_identity_lookup_uses_lock_and_strong_user_read():
    table = MagicMock()
    table.get.side_effect = [
        {"user_id": "user-1"},
        {"id": "user-1", "email": "user@example.com"},
    ]

    user = DynamoTransaction(table).get_user_by_email("USER@Example.com")

    assert user == {"id": "user-1", "email": "user@example.com"}
    assert table.get.call_args_list[0].args == ("EMAIL#user@example.com", "LOCK")
    assert table.get.call_args_list[1].args == ("USER#user-1", "PROFILE")
    table.query.assert_not_called()


def test_dynamodb_user_update_releases_old_email_and_subject_locks():
    table = MagicMock()

    def build_item(pk, sk, entity_type, data, gsi1=None, gsi2=None, gsi3=None):
        item = {"pk": pk, "sk": sk, "data": data}
        if gsi1:
            item["gsi1pk"] = gsi1[0]
        if gsi2:
            item["gsi2pk"] = gsi2[0]
        if gsi3:
            item["gsi3pk"] = gsi3[0]
        return item

    table.build_item.side_effect = build_item
    transaction = DynamoTransaction(table)
    transaction.put_user(
        user_record("user-1", "new@example.com", "new-subject"),
        expected_version=1,
        previous_email="old@example.com",
        previous_auth_subject="old-subject",
    )

    operations = transaction._operations
    deleted = {
        operation["Delete"]["Key"]["pk"]
        for operation in operations
        if "Delete" in operation
    }
    assert deleted == {"EMAIL#old@example.com", "AUTH#old-subject"}
    assert any(
        operation.get("Put", {}).get("Item", {}).get("pk")
        == "EMAIL#new@example.com"
        for operation in operations
    )
    assert any(
        operation.get("Put", {}).get("Item", {}).get("pk")
        == "AUTH#new-subject"
        for operation in operations
    )


def test_dynamodb_event_and_booking_key_design_without_aws():
    table = MagicMock()

    DynamoEventRepository(table).put(
        "event-1",
        event_record("event-1", "company-1"),
    )
    event_call = table.put.call_args
    assert event_call.args[0] == "EVENT#event-1"
    assert event_call.kwargs["gsi1"][0] == "EVENTS"
    assert event_call.kwargs["gsi2"][0] == "COMPANY#company-1"

    table.reset_mock()
    DynamoBookingRepository(table).put(
        "booking-1",
        booking_record("booking-1", "event-1", "client-1", "company-1"),
    )
    booking_call = table.put.call_args
    assert booking_call.args[0] == "BOOKING#booking-1"
    assert booking_call.kwargs["gsi1"][0] == "CUSTOMER#client-1"
    assert booking_call.kwargs["gsi2"][0] == "COMPANY#company-1"
    assert booking_call.kwargs["gsi3"][0] == "EVENT#event-1"


def test_persistence_settings_reject_sqlite_outside_local():
    cognito = {
        "cognito_region": "us-east-1",
        "cognito_user_pool_id": "pool",
        "cognito_app_client_id": "client",
    }
    with pytest.raises(RuntimeError):
        Settings(
            environment="production",
            auth_provider="cognito",
            persistence_provider="sqlite",
            notification_provider="aws",
            metrics_provider="cloudwatch",
            **cognito,
        ).validate()
    Settings(
        environment="production",
        auth_provider="cognito",
        persistence_provider="dynamodb",
        dynamodb_table_name="easyreserves",
        aws_region="us-east-1",
        notification_provider="aws",
        metrics_provider="cloudwatch",
        **cognito,
    ).validate()


def test_persistence_settings_require_dynamodb_table():
    cognito = {
        "cognito_region": "us-east-1",
        "cognito_user_pool_id": "pool",
        "cognito_app_client_id": "client",
    }
    with pytest.raises(RuntimeError):
        Settings(
            environment="staging",
            auth_provider="cognito",
            persistence_provider="dynamodb",
            aws_region="us-east-1",
            **cognito,
        ).validate()
