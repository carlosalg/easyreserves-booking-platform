import jwt
import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from fastapi.testclient import TestClient

from app import main
from app.api import deps
from app.core.auth import Principal, principal_from_cognito_payload, role_from_groups
from app.core.config import Settings
from app.core.local_auth import (
    LOCAL_AUTH_ALGORITHM,
    LOCAL_AUTH_AUDIENCE,
    LOCAL_AUTH_ISSUER,
    get_local_secret,
    identity_for_key,
    issue_local_token,
)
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
from app.services.local_seed import seed_local_data


@pytest.fixture(autouse=True)
def reset_local_state():
    users_repo.clear()
    events_repo.clear()
    bookings_repo.clear()
    ledger_repo.clear()
    reviews_repo.clear()
    favorites_repo.clear()
    audit_repo.clear()
    repositories.idempotency.clear()
    repositories.notifications.clear()
    seed_local_data(with_resources=False)


def api_client() -> TestClient:
    return TestClient(main.app)


def login(identity: str = "client") -> dict[str, str]:
    response = api_client().post("/auth/local/login", json={"identity": identity})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_local_identities_expose_the_three_roles():
    response = api_client().get("/auth/local/identities")
    assert response.status_code == 200
    payload = response.json()
    assert {item["role"] for item in payload} == {"CLIENT", "COMPANY", "ADMIN"}


def test_local_login_issues_a_token_and_me_returns_the_profile():
    client = identity_for_key("client")
    assert client is not None

    response = api_client().post("/auth/local/login", json={"identity": "client"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["token_type"] == "bearer"
    assert payload["access_token"].count(".") == 2

    account = api_client().get(
        "/auth/me",
        headers={"Authorization": f"Bearer {payload['access_token']}"},
    )
    assert account.status_code == 200
    assert account.json()["role"] == "CLIENT"
    assert account.json()["id"] == client.id


def test_local_token_is_required_for_protected_routes():
    assert api_client().get("/auth/me").status_code == 401
    assert api_client().get("/clients/11111111-1111-4111-8111-111111111111/bookings").status_code == 401


def test_client_and_company_cannot_access_each_other_resources():
    company = identity_for_key("company")
    client = identity_for_key("client")
    assert company and client

    forbidden = api_client().get(
        f"/companies/{company.id}/dashboard",
        headers=login("client"),
    )
    assert forbidden.status_code == 403

    own = api_client().get(
        f"/companies/{company.id}/dashboard",
        headers=login("company"),
    )
    assert own.status_code == 200

    own_client = api_client().get(
        f"/clients/{client.id}/bookings",
        headers=login("client"),
    )
    assert own_client.status_code == 200


def test_admin_can_read_another_account():
    client = identity_for_key("client")
    assert client
    response = api_client().get(
        f"/users/{client.id}",
        headers=login("admin"),
    )
    assert response.status_code == 200
    assert response.json()["id"] == client.id


def test_expired_local_token_is_rejected():
    client = identity_for_key("client")
    assert client
    token = issue_local_token(client, ttl_seconds=-1)
    response = api_client().get(
        "/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 401


def test_tampered_local_role_is_rejected():
    client = identity_for_key("client")
    assert client
    token = issue_local_token(client)
    payload = jwt.decode(
        token,
        get_local_secret(),
        algorithms=[LOCAL_AUTH_ALGORITHM],
        issuer=LOCAL_AUTH_ISSUER,
        audience=LOCAL_AUTH_AUDIENCE,
    )
    payload["role"] = "ADMIN"
    tampered = jwt.encode(payload, get_local_secret(), algorithm=LOCAL_AUTH_ALGORITHM)
    response = api_client().get(
        "/auth/me",
        headers={"Authorization": f"Bearer {tampered}"},
    )
    assert response.status_code == 401


def test_roles_are_not_inferred_from_missing_groups():
    assert role_from_groups([]) is None
    assert role_from_groups(["UNKNOWN"]) is None


def cognito_access_payload(**overrides) -> dict:
    payload = {
        "token_use": "access",
        "client_id": "client",
        "scope": "openid email profile",
        "sub": "subject-1",
        "cognito:groups": ["COMPANY"],
        "username": "empresa@example.com",
    }
    payload.update(overrides)
    return payload


def cognito_id_payload(**overrides) -> dict:
    payload = {
        "token_use": "id",
        "aud": "client",
        "sub": "subject-1",
        "email": "EMPRESA@example.com",
        "email_verified": True,
        "name": "Empresa",
        "cognito:username": "empresa@example.com",
    }
    payload.update(overrides)
    return payload


def test_cognito_access_payload_requires_access_client_scope_and_group(monkeypatch):
    settings = Settings(
        environment="staging",
        auth_provider="cognito",
        cognito_region="us-east-1",
        cognito_user_pool_id="pool",
        cognito_app_client_id="client",
        cognito_required_scopes=("openid",),
    )
    monkeypatch.setattr("app.core.auth.settings", settings)

    valid = cognito_access_payload()
    principal = principal_from_cognito_payload(valid)
    assert principal.role == "COMPANY"
    assert principal.provider == "cognito"
    # El access token por defecto no contiene el correo ni su verificación.
    assert principal.email is None
    assert principal.email_verified is False

    with pytest.raises(HTTPException) as error:
        principal_from_cognito_payload({**valid, "token_use": "id"})
    assert error.value.status_code == 401

    with pytest.raises(HTTPException) as error:
        principal_from_cognito_payload({**valid, "client_id": "otro"})
    assert error.value.status_code == 401

    with pytest.raises(HTTPException) as error:
        principal_from_cognito_payload({**valid, "scope": "email"})
    assert error.value.status_code == 403

    with pytest.raises(HTTPException) as error:
        principal_from_cognito_payload({**valid, "cognito:groups": []})
    assert error.value.status_code == 403


def test_cognito_identity_attributes_come_only_from_a_matching_id_token(
    monkeypatch,
):
    settings = Settings(
        environment="staging",
        auth_provider="cognito",
        cognito_region="us-east-1",
        cognito_user_pool_id="pool",
        cognito_app_client_id="client",
        cognito_required_scopes=("openid",),
    )
    monkeypatch.setattr("app.core.auth.settings", settings)

    # Aunque un access token manipulado por configuración incluyera email,
    # no se usa: la identidad se toma del ID token validado.
    access = cognito_access_payload(
        email="atacante@example.com",
        email_verified=True,
    )
    principal = principal_from_cognito_payload(access)
    assert principal.email is None
    assert principal.email_verified is False

    principal = principal_from_cognito_payload(access, cognito_id_payload())
    assert principal.email == "empresa@example.com"
    assert principal.email_verified is True
    assert principal.name == "Empresa"
    assert principal.username == "empresa@example.com"

    for claim in (False, None, "true", 1):
        unverified = principal_from_cognito_payload(
            access,
            cognito_id_payload(email_verified=claim),
        )
        assert unverified.email == "empresa@example.com"
        assert unverified.email_verified is False

    invalid_email = principal_from_cognito_payload(
        access,
        cognito_id_payload(email="no-es-correo", email_verified=True),
    )
    assert invalid_email.email is None
    assert invalid_email.email_verified is False

    with pytest.raises(HTTPException) as error:
        principal_from_cognito_payload(
            access,
            cognito_id_payload(token_use="access"),
        )
    assert error.value.status_code == 401

    with pytest.raises(HTTPException) as error:
        principal_from_cognito_payload(
            access,
            cognito_id_payload(aud="otro"),
        )
    assert error.value.status_code == 401

    with pytest.raises(HTTPException) as error:
        principal_from_cognito_payload(
            access,
            cognito_id_payload(sub="otro-usuario"),
        )
    assert error.value.status_code == 401


def test_google_identity_does_not_grant_roles_by_itself(monkeypatch):
    settings = Settings(
        environment="staging",
        auth_provider="cognito",
        cognito_region="us-east-1",
        cognito_user_pool_id="pool",
        cognito_app_client_id="client",
        cognito_required_scopes=("openid",),
    )
    monkeypatch.setattr("app.core.auth.settings", settings)

    google_identity = [
        {
            "providerName": "Google",
            "providerType": "Google",
            "primary": "true",
            "userId": "google-subject",
        }
    ]
    access = cognito_access_payload(
        **{"cognito:groups": []},
        identities=google_identity,
    )
    with pytest.raises(HTTPException) as error:
        principal_from_cognito_payload(access)
    assert error.value.status_code == 403

    access["cognito:groups"] = ["CLIENT"]
    identity = cognito_id_payload(
        email="persona@gmail.com",
        email_verified=True,
        identities=google_identity,
    )
    principal = principal_from_cognito_payload(access, identity)
    assert principal.role == "CLIENT"
    assert principal.email == "persona@gmail.com"
    assert principal.email_verified is True


def test_principal_dependency_forwards_the_id_token_header(monkeypatch):
    captured: list[tuple[str, str | None]] = []

    def fake_verify(token: str, id_token: str | None = None) -> Principal:
        captured.append((token, id_token))
        return Principal(
            subject="subject-1",
            email=None,
            name=None,
            username=None,
            groups=("CLIENT",),
            scopes=("openid",),
            role="CLIENT",
            token_use="access",
            provider="cognito",
        )

    monkeypatch.setattr(deps, "verify_token", fake_verify)
    principal = deps.get_principal(
        HTTPAuthorizationCredentials(scheme="Bearer", credentials="access-token"),
        "id-token",
    )

    assert principal.subject == "subject-1"
    assert captured == [("access-token", "id-token")]


def test_settings_reject_local_auth_outside_local():
    with pytest.raises(RuntimeError):
        Settings(environment="staging", auth_provider="local").validate()
    with pytest.raises(RuntimeError):
        Settings(environment="production", auth_provider="local").validate()


def test_settings_require_cognito_configuration_in_real_environments():
    with pytest.raises(RuntimeError):
        Settings(environment="staging", auth_provider="cognito").validate()
    with pytest.raises(RuntimeError):
        Settings(environment="production", auth_provider="cognito").validate()


def test_settings_allow_local_auth_only_in_local():
    Settings(environment="local", auth_provider="local").validate()
