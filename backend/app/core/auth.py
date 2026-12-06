from dataclasses import dataclass
from functools import lru_cache
from typing import Any

import jwt
from fastapi import HTTPException, status
from jwt import PyJWKClient
from jwt.exceptions import PyJWKClientConnectionError, PyJWKClientError

from app.core.config import settings
from app.core.identity import is_valid_email, normalize_email

_COGNITO_ALGORITHM = "RS256"
_ROLE_PRIORITY = ("ADMIN", "COMPANY", "CLIENT")
COGNITO_ID_TOKEN_HEADER = "X-Cognito-Id-Token"


@dataclass(frozen=True)
class Principal:
    """Identidad verificada, independientemente del proveedor."""

    subject: str
    email: str | None
    name: str | None
    username: str | None
    groups: tuple[str, ...]
    scopes: tuple[str, ...]
    role: str
    token_use: str
    provider: str
    email_verified: bool = False


def _unauthorized(detail: str = "Sesión requerida o inválida") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def role_from_groups(groups: list[str]) -> str | None:
    for role in _ROLE_PRIORITY:
        if role in groups:
            return role
    return None


def _identity_claims_from_id_payload(
    id_payload: dict[str, Any], access_subject: str
) -> tuple[str | None, str | None, str | None, bool]:
    """Extrae atributos del ID token, que sí los contiene por defecto.

    El ID token ya debe haber sido validado criptográficamente por el
    verificador. Aquí se vuelven a comprobar tipo, audiencia y sujeto para que
    la regla también se aplique cuando se prueba la función de forma aislada.
    """

    if id_payload.get("token_use") != "id":
        raise _unauthorized("El token de identidad no es un ID token de Cognito")
    if id_payload.get("aud") != settings.cognito_app_client_id:
        raise _unauthorized("El token de identidad no pertenece a esta aplicación")
    if id_payload.get("sub") != access_subject:
        raise _unauthorized("El token de identidad no corresponde al mismo usuario")

    raw_email = id_payload.get("email")
    email = normalize_email(raw_email) if isinstance(raw_email, str) else None
    if email and not is_valid_email(email):
        email = None
    # Solo un booleano true demuestra verificación. Un claim ausente, un
    # string "true" o cualquier otro tipo no se consideran verificados.
    email_verified = id_payload.get("email_verified") is True and email is not None
    name = id_payload.get("name")
    username = id_payload.get("cognito:username") or id_payload.get("username")
    return (
        email,
        name if isinstance(name, str) else None,
        username if isinstance(username, str) else None,
        email_verified,
    )


def principal_from_cognito_payload(
    payload: dict[str, Any],
    id_payload: dict[str, Any] | None = None,
) -> Principal:
    """Convierte claims ya verificados en la identidad de la API.

    El access token es la autoridad para autenticar y autorizar: tipo de token,
    aplicación, scopes, sujeto y grupos. Por configuración, Cognito no incluye
    `email` ni `email_verified` en el access token: esos atributos se leen del
    ID token, que debe venir validado y con el mismo `sub`.

    Se separa del JWKS para poder probar las reglas sin descargar claves reales
    de Cognito. Cuando no se recibe ID token, la identidad queda sin correo y
    sin verificación; nunca se rellenan esos campos desde el access token ni
    desde el cuerpo de la solicitud.
    """

    if payload.get("token_use") != "access":
        raise _unauthorized("La API requiere un access token de Cognito")
    if payload.get("client_id") != settings.cognito_app_client_id:
        raise _unauthorized("El token no pertenece a esta aplicación")

    scopes = tuple(str(payload.get("scope", "")).split())
    missing_scopes = [
        scope for scope in settings.cognito_required_scopes if scope not in scopes
    ]
    if missing_scopes:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="El token no tiene los scopes requeridos por la API",
        )

    subject = payload.get("sub")
    if not isinstance(subject, str) or not subject:
        raise _unauthorized("El token no identifica un usuario")

    raw_groups = payload.get("cognito:groups") or []
    if isinstance(raw_groups, str):
        raw_groups = [raw_groups]
    groups = tuple(str(group) for group in raw_groups if group)
    role = role_from_groups(list(groups))
    if role is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="La cuenta no tiene un grupo de acceso reconocido",
        )

    email: str | None = None
    name: str | None = None
    username: str | None = None
    email_verified = False
    if id_payload is not None:
        email, name, username, email_verified = _identity_claims_from_id_payload(
            id_payload, subject
        )
    else:
        # `username` sí es un claim estándar del access token y solo se usa
        # como dato de presentación. No se usa como correo.
        raw_username = payload.get("username")
        username = raw_username if isinstance(raw_username, str) else None

    return Principal(
        subject=subject,
        email=email,
        name=name,
        username=username,
        groups=groups,
        scopes=scopes,
        role=role,
        token_use="access",
        provider="cognito",
        email_verified=email_verified,
    )


class CognitoVerifier:
    """Verifica access tokens de Cognito contra el JWKS del User Pool.

    El ID token es opcional para las rutas que solo necesitan identidad y rol,
    pero es obligatorio para obtener correo y estado de verificación. Cuando se
    usa, se valida con la misma JWKS y se exige que su `sub` coincida con el
    del access token.
    """

    def __init__(self) -> None:
        if not settings.auth_configured:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="La autenticación con Cognito no está configurada en este entorno",
            )
        self._jwks = PyJWKClient(settings.cognito_jwks_url)

    def _decode(self, token: str, expected_use: str) -> dict[str, Any]:
        try:
            signing_key = self._jwks.get_signing_key_from_jwt(token)
            options: dict[str, Any] = {
                "require": ["exp", "iat", "sub", "token_use"],
                "verify_aud": expected_use == "id",
            }
            kwargs: dict[str, Any] = {
                "algorithms": [_COGNITO_ALGORITHM],
                "issuer": settings.cognito_issuer,
                "options": options,
            }
            if expected_use == "id":
                kwargs["audience"] = settings.cognito_app_client_id
            payload: dict[str, Any] = jwt.decode(
                token,
                signing_key.key,
                **kwargs,
            )
        except HTTPException:
            raise
        except jwt.ExpiredSignatureError as error:
            raise _unauthorized("La sesión expiró") from error
        except PyJWKClientConnectionError as error:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="No se pudo validar la sesión en este momento",
            ) from error
        except PyJWKClientError as error:
            raise _unauthorized() from error
        except (jwt.PyJWTError, ValueError, TypeError) as error:
            raise _unauthorized() from error

        if payload.get("token_use") != expected_use:
            raise _unauthorized()
        return payload

    def verify(self, token: str, id_token: str | None = None) -> Principal:
        access_payload = self._decode(token, "access")
        id_payload = self._decode(id_token, "id") if id_token else None
        return principal_from_cognito_payload(access_payload, id_payload)


@lru_cache(maxsize=1)
def get_verifier() -> CognitoVerifier:
    return CognitoVerifier()


def verify_token(token: str, id_token: str | None = None) -> Principal:
    if settings.auth_provider == "local":
        # Importación diferida para que el módulo local pueda reutilizar
        # Principal sin crear un ciclo de importación.
        from app.core.local_auth import verify_local_token

        return verify_local_token(token)
    return get_verifier().verify(token, id_token)
