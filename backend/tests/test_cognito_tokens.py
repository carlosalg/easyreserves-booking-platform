import time
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException

from app.core.auth import CognitoVerifier
from app.core.config import Settings


def _settings() -> Settings:
    return Settings(
        environment="staging",
        auth_provider="cognito",
        cognito_region="us-east-1",
        cognito_user_pool_id="pool",
        cognito_app_client_id="client",
        cognito_required_scopes=("openid",),
    )


def _key_pair():
    private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
    )
    return private_key, private_key.public_key()


def _claims(token_use: str, *, sub: str = "subject-1", **overrides):
    now = int(time.time())
    payload = {
        "iss": _settings().cognito_issuer,
        "sub": sub,
        "token_use": token_use,
        "iat": now,
        "exp": now + 300,
    }
    if token_use == "access":
        payload.update(
            {
                "client_id": "client",
                "scope": "openid email profile",
                "cognito:groups": ["CLIENT"],
                "username": "persona@example.com",
            }
        )
    else:
        payload.update(
            {
                "aud": "client",
                "email": "Persona@Example.com",
                "email_verified": True,
                "name": "Persona",
                "cognito:username": "persona@example.com",
            }
        )
    payload.update(overrides)
    return payload


def _token(private_key, payload: dict) -> str:
    return jwt.encode(payload, private_key, algorithm="RS256")


def _verifier(monkeypatch, public_key) -> CognitoVerifier:
    settings = _settings()
    monkeypatch.setattr("app.core.auth.settings", settings)
    monkeypatch.setattr(
        "app.core.auth.PyJWKClient",
        lambda _url: SimpleNamespace(
            get_signing_key_from_jwt=lambda _token: SimpleNamespace(key=public_key)
        ),
    )
    return CognitoVerifier()


def test_access_and_id_tokens_are_validated_and_share_the_subject(monkeypatch):
    private_key, public_key = _key_pair()
    verifier = _verifier(monkeypatch, public_key)

    access = _token(private_key, _claims("access"))
    identity = _token(private_key, _claims("id"))

    principal = verifier.verify(access, identity)
    assert principal.subject == "subject-1"
    assert principal.role == "CLIENT"
    assert principal.email == "persona@example.com"
    assert principal.email_verified is True
    assert principal.name == "Persona"

    access_only = verifier.verify(access)
    assert access_only.email is None
    assert access_only.email_verified is False


def test_id_token_must_match_subject_audience_and_token_use(monkeypatch):
    private_key, public_key = _key_pair()
    verifier = _verifier(monkeypatch, public_key)
    access = _token(private_key, _claims("access"))

    identity_as_access = _claims("id")
    identity_as_access["token_use"] = "access"
    invalid_claims = (
        _claims("id", sub="otro-usuario"),
        _claims("id", aud="otra-aplicacion"),
        identity_as_access,
    )
    for claims in invalid_claims:
        with pytest.raises(HTTPException) as error:
            verifier.verify(access, _token(private_key, claims))
        assert error.value.status_code == 401


def test_id_token_is_rejected_when_expired_or_signed_by_another_key(monkeypatch):
    private_key, public_key = _key_pair()
    verifier = _verifier(monkeypatch, public_key)
    access = _token(private_key, _claims("access"))

    expired = _claims("id", exp=int(time.time()) - 1)
    with pytest.raises(HTTPException) as error:
        verifier.verify(access, _token(private_key, expired))
    assert error.value.status_code == 401

    other_private_key, _ = _key_pair()
    with pytest.raises(HTTPException) as error:
        verifier.verify(access, _token(other_private_key, _claims("id")))
    assert error.value.status_code == 401


def test_auth_errors_do_not_echo_token_values(monkeypatch):
    private_key, public_key = _key_pair()
    verifier = _verifier(monkeypatch, public_key)
    access = _token(private_key, _claims("access"))
    identity = _token(private_key, _claims("id", sub="otro-usuario"))

    with pytest.raises(HTTPException) as error:
        verifier.verify(access, identity)

    detail = str(error.value.detail)
    assert access not in detail
    assert identity not in detail


def test_tokens_from_another_issuer_are_rejected(monkeypatch):
    private_key, public_key = _key_pair()
    verifier = _verifier(monkeypatch, public_key)
    other_issuer = "https://cognito-idp.us-east-1.amazonaws.com/otro-pool"

    with pytest.raises(HTTPException) as error:
        verifier.verify(_token(private_key, _claims("access", iss=other_issuer)))
    assert error.value.status_code == 401

    with pytest.raises(HTTPException) as error:
        verifier.verify(
            _token(private_key, _claims("access")),
            _token(private_key, _claims("id", iss=other_issuer)),
        )
    assert error.value.status_code == 401


def test_access_token_cannot_be_replaced_by_an_id_token(monkeypatch):
    private_key, public_key = _key_pair()
    verifier = _verifier(monkeypatch, public_key)

    with pytest.raises(HTTPException) as error:
        verifier.verify(_token(private_key, _claims("id")))
    assert error.value.status_code == 401


def test_unverified_id_token_email_is_not_marked_verified(monkeypatch):
    private_key, public_key = _key_pair()
    verifier = _verifier(monkeypatch, public_key)

    access = _token(private_key, _claims("access"))
    identity = _token(
        private_key,
        _claims("id", email_verified="true"),
    )

    principal = verifier.verify(access, identity)
    assert principal.email == "persona@example.com"
    assert principal.email_verified is False
