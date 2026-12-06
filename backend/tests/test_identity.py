from concurrent.futures import ThreadPoolExecutor
import threading
from uuid import uuid4

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.repositories import (
    audit_repo,
    bookings_repo,
    events_repo,
    favorites_repo,
    ledger_repo,
    repositories,
    reviews_repo,
    users_repo,
)
from app.repositories.base import PersistenceConflictError
from app.schemas.auth import ProfileIn
from app.schemas.users import UserIn
from app.services import users as users_service


@pytest.fixture(autouse=True)
def reset_state():
    users_repo.clear()
    events_repo.clear()
    bookings_repo.clear()
    ledger_repo.clear()
    reviews_repo.clear()
    favorites_repo.clear()
    audit_repo.clear()
    repositories.idempotency.clear()
    repositories.notifications.clear()


def profile(name: str = "Persona") -> ProfileIn:
    return ProfileIn(
        name=name,
        country="Colombia",
        department="Valle del Cauca",
        city="Cali",
    )


def legacy_user(email: str = "legacy@example.com", role: str = "COMPANY") -> dict:
    return users_service.create_user(
        UserIn(
            name="Cuenta heredada",
            email=email,
            role=role,
            country="Colombia",
            department="Valle del Cauca",
            city="Cali",
        )
    )


def test_new_profile_requires_a_verified_email():
    for verified in (False, None):
        with pytest.raises(HTTPException) as error:
            users_service.upsert_profile(
                "subject-without-verified-email",
                "persona@example.com",
                "CLIENT",
                "cognito",
                profile(),
                email_verified=verified,
            )
        assert error.value.status_code == 422

    assert users_repo.list_all() == []


def test_auth_subject_is_opaque_and_case_sensitive():
    created = users_service.upsert_profile(
        "Subject-Case-Sensitive",
        "subject@example.com",
        "CLIENT",
        "cognito",
        profile(),
        email_verified=True,
    )

    assert users_repo.get_by_auth_subject("Subject-Case-Sensitive")["id"] == created["id"]
    assert users_repo.get_by_auth_subject("subject-case-sensitive") is None


def test_new_profile_normalizes_email_and_reserves_both_identifiers():
    created = users_service.upsert_profile(
        "cognito-subject-1",
        "Persona@Example.COM",
        "CLIENT",
        "cognito",
        profile(),
        email_verified=True,
    )

    assert created["email"] == "persona@example.com"
    assert created["auth_subject"] == "cognito-subject-1"
    assert created["cognito_sub"] == "cognito-subject-1"
    assert created["role"] == "CLIENT"
    assert users_repo.get_by_email("PERSONA@example.com")["id"] == created["id"]
    assert users_repo.get_by_auth_subject("cognito-subject-1")["id"] == created["id"]


def test_matching_legacy_email_is_not_linked_automatically():
    legacy = legacy_user("legacy@example.com", role="COMPANY")

    with pytest.raises(HTTPException) as error:
        users_service.upsert_profile(
            "new-cognito-subject",
            "LEGACY@example.com",
            "CLIENT",
            "cognito",
            profile(),
            email_verified=True,
        )

    assert error.value.status_code == 409
    stored = users_repo.get(legacy["id"])
    assert stored["role"] == "COMPANY"
    assert stored.get("auth_subject") is None
    assert stored.get("cognito_sub") is None
    assert len(users_repo.list_all()) == 1


def test_another_cognito_subject_cannot_take_an_existing_verified_email():
    first = users_service.upsert_profile(
        "subject-a",
        "shared@example.com",
        "CLIENT",
        "cognito",
        profile(),
        email_verified=True,
    )

    with pytest.raises(HTTPException) as error:
        users_service.upsert_profile(
            "subject-b",
            "shared@example.com",
            "COMPANY",
            "cognito",
            profile("Otra persona"),
            email_verified=True,
        )

    assert error.value.status_code == 409
    assert len(users_repo.list_all()) == 1
    assert users_repo.get(first["id"])["role"] == "CLIENT"


def test_existing_subject_updates_email_only_when_verified_and_releases_old_lock():
    created = users_service.upsert_profile(
        "subject-update",
        "old@example.com",
        "CLIENT",
        "cognito",
        profile(),
        email_verified=True,
    )

    updated = users_service.upsert_profile(
        "subject-update",
        "NEW@example.com",
        "CLIENT",
        "cognito",
        profile("Nombre actualizado"),
        email_verified=True,
    )

    assert updated["id"] == created["id"]
    assert updated["email"] == "new@example.com"
    assert updated["name"] == "Nombre actualizado"
    assert users_repo.get_by_email("old@example.com") is None
    assert users_repo.get_by_email("new@example.com")["id"] == created["id"]


def test_existing_subject_cannot_move_to_an_email_owned_by_another_account():
    first = users_service.upsert_profile(
        "subject-first",
        "first@example.com",
        "CLIENT",
        "cognito",
        profile("Primera"),
        email_verified=True,
    )
    second = users_service.upsert_profile(
        "subject-second",
        "second@example.com",
        "CLIENT",
        "cognito",
        profile("Segunda"),
        email_verified=True,
    )

    with pytest.raises(HTTPException) as error:
        users_service.upsert_profile(
            "subject-first",
            "second@example.com",
            "CLIENT",
            "cognito",
            profile("Intento"),
            email_verified=True,
        )

    assert error.value.status_code == 409
    assert users_repo.get(first["id"])["email"] == "first@example.com"
    assert users_repo.get(second["id"])["email"] == "second@example.com"


def test_existing_subject_keeps_email_when_new_claim_is_unverified():
    created = users_service.upsert_profile(
        "subject-unverified",
        "stable@example.com",
        "CLIENT",
        "cognito",
        profile(),
        email_verified=True,
    )

    users_service.upsert_profile(
        "subject-unverified",
        "attacker@example.com",
        "CLIENT",
        "cognito",
        profile(),
        email_verified=False,
    )

    assert users_repo.get(created["id"])["email"] == "stable@example.com"
    assert users_repo.get_by_email("attacker@example.com") is None


def test_user_email_is_validated_and_normalized_at_the_schema_boundary():
    with pytest.raises(ValidationError):
        UserIn(
            name="Sin correo válido",
            email="no-es-un-correo",
            role="CLIENT",
            country="Colombia",
            department="Valle",
            city="Cali",
        )


def test_email_uniqueness_is_case_insensitive_at_creation():
    first = legacy_user("Mixed.Case@Example.com", role="CLIENT")
    assert first["email"] == "mixed.case@example.com"

    with pytest.raises(HTTPException) as error:
        legacy_user("mixed.case@example.com", role="CLIENT")
    assert error.value.status_code == 409


def test_direct_transaction_rejects_duplicate_auth_subject():
    users_service.upsert_profile(
        "subject-locked",
        "first@example.com",
        "CLIENT",
        "cognito",
        profile(),
        email_verified=True,
    )

    with pytest.raises(PersistenceConflictError):
        with repositories.transaction() as tx:
            tx.put_user(
                {
                    "id": str(uuid4()),
                    "email": "second@example.com",
                    "auth_subject": "subject-locked",
                    "auth_provider": "cognito",
                    "role": "CLIENT",
                },
                expected_version=None,
            )

    assert len(users_repo.list_all()) == 1


def test_concurrent_profile_upsert_creates_one_account():
    barrier = threading.Barrier(2)

    def upsert() -> str:
        barrier.wait()
        try:
            users_service.upsert_profile(
                "concurrent-subject",
                "concurrent@example.com",
                "CLIENT",
                "cognito",
                profile(),
                email_verified=True,
            )
            return "ok"
        except HTTPException as error:
            return str(error.status_code)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: upsert(), (0, 1)))

    assert len(users_repo.list_all()) == 1
    assert results.count("ok") >= 1
    assert set(results).issubset({"ok", "409"})
