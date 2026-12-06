import os
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import jwt
from fastapi import HTTPException, status

from app.core.auth import Principal
from app.core.config import settings

LOCAL_AUTH_ISSUER = "easyreserves-local"
LOCAL_AUTH_AUDIENCE = "easyreserves-local-api"
LOCAL_AUTH_ALGORITHM = "HS256"
_LOCAL_SECRET_FILE = Path(__file__).resolve().parents[2] / ".local" / "dev-auth-secret"


@dataclass(frozen=True)
class LocalIdentity:
    key: str
    id: str
    subject: str
    email: str
    name: str
    role: str
    country: str = "Colombia"
    department: str = "Valle del Cauca"
    city: str = "Cali"
    zone: str | None = None
    bio: str = ""
    owner_name: str | None = None
    tax_id: str | None = None
    currency: str = "COP"


LOCAL_IDENTITIES: tuple[LocalIdentity, ...] = (
    LocalIdentity(
        key="client",
        id="11111111-1111-4111-8111-111111111111",
        subject="local-client",
        email="cliente@local.easyreserves",
        name="Valentina Ríos",
        role="CLIENT",
        zone="Centro",
        bio="Cliente de desarrollo para probar reservas y tiquetes.",
    ),
    LocalIdentity(
        key="company",
        id="22222222-2222-4222-8222-222222222222",
        subject="local-company",
        email="empresa@local.easyreserves",
        name="Casa Nómada Eventos",
        role="COMPANY",
        zone="Granada",
        bio="Empresa de desarrollo para probar la mesa de operación.",
        owner_name="Mariana Ospina",
        tax_id="900000000-1",
    ),
    LocalIdentity(
        key="admin",
        id="33333333-3333-4333-8333-333333333333",
        subject="local-admin",
        email="admin@local.easyreserves",
        name="Administración local",
        role="ADMIN",
        bio="Cuenta administrativa exclusiva del entorno local.",
    ),
)

LOCAL_IDENTITIES_BY_KEY = {identity.key: identity for identity in LOCAL_IDENTITIES}
LOCAL_IDENTITIES_BY_SUBJECT = {identity.subject: identity for identity in LOCAL_IDENTITIES}


def _ensure_local_enabled() -> None:
    if settings.environment != "local" or settings.auth_provider != "local":
        # No revelar si el endpoint existe en un ambiente real.
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No encontrado")


def _secret_path() -> Path:
    configured = settings.local_auth_secret_file.strip()
    return Path(configured) if configured else _LOCAL_SECRET_FILE


def get_local_secret() -> str:
    """Devuelve el secreto local, generándolo en un archivo ignorado.

    No se versiona ni se comparte con Cognito. En producción este módulo no se
    utiliza porque el proveedor local está prohibido.
    """

    configured = settings.local_auth_secret.strip()
    if configured:
        return configured

    path = _secret_path()
    if path.exists():
        stored = path.read_text(encoding="utf-8").strip()
        if stored:
            return stored

    path.parent.mkdir(parents=True, exist_ok=True)
    generated = secrets.token_urlsafe(48)
    path.write_text(generated + "\n", encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        # En Windows el permiso POSIX no siempre aplica; el archivo sigue
        # dentro de .local/, que está ignorado por Git.
        pass
    return generated


def identity_for_key(key: str) -> LocalIdentity | None:
    return LOCAL_IDENTITIES_BY_KEY.get(key)


def identity_for_subject(subject: str) -> LocalIdentity | None:
    return LOCAL_IDENTITIES_BY_SUBJECT.get(subject)


def public_identities() -> list[dict]:
    return [
        {
            "key": identity.key,
            "role": identity.role,
            "name": identity.name,
            "email": identity.email,
            "description": _identity_description(identity.role),
        }
        for identity in LOCAL_IDENTITIES
    ]


def _identity_description(role: str) -> str:
    if role == "CLIENT":
        return "Reserva eventos, consulta tus tiquetes y prueba la cancelación."
    if role == "COMPANY":
        return "Publica eventos, revisa reservas, asistencias y finanzas."
    return "Acceso administrativo de desarrollo; el panel admin todavía no existe."


def issue_local_token(identity: LocalIdentity, ttl_seconds: int | None = None) -> str:
    _ensure_local_enabled()
    now = datetime.now(timezone.utc)
    lifetime = (
        ttl_seconds
        if ttl_seconds is not None
        else settings.local_auth_ttl_minutes * 60
    )
    payload = {
        "iss": LOCAL_AUTH_ISSUER,
        "aud": LOCAL_AUTH_AUDIENCE,
        "sub": identity.subject,
        "role": identity.role,
        "email": identity.email,
        "name": identity.name,
        "iat": now,
        "exp": now + timedelta(seconds=lifetime),
        "token_use": "access",
        "auth_provider": "local",
        "jti": str(uuid4()),
    }
    return jwt.encode(payload, get_local_secret(), algorithm=LOCAL_AUTH_ALGORITHM)


def verify_local_token(token: str) -> Principal:
    _ensure_local_enabled()

    try:
        payload = jwt.decode(
            token,
            get_local_secret(),
            algorithms=[LOCAL_AUTH_ALGORITHM],
            issuer=LOCAL_AUTH_ISSUER,
            audience=LOCAL_AUTH_AUDIENCE,
            options={
                "require": [
                    "exp",
                    "iat",
                    "sub",
                    "role",
                    "token_use",
                    "auth_provider",
                ]
            },
        )
    except jwt.ExpiredSignatureError as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="La sesión local expiró",
            headers={"WWW-Authenticate": "Bearer"},
        ) from error
    except (jwt.PyJWTError, ValueError, TypeError) as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token local inválido",
            headers={"WWW-Authenticate": "Bearer"},
        ) from error

    if payload.get("token_use") != "access":
        raise HTTPException(status_code=401, detail="Tipo de token local no permitido")
    if payload.get("auth_provider") != "local":
        raise HTTPException(status_code=401, detail="Proveedor de token no permitido")

    subject = str(payload.get("sub", ""))
    identity = identity_for_subject(subject)
    if identity is None:
        raise HTTPException(status_code=401, detail="Identidad local desconocida")
    if payload.get("role") != identity.role:
        raise HTTPException(status_code=401, detail="El rol del token local no coincide")

    return Principal(
        subject=identity.subject,
        email=identity.email,
        name=identity.name,
        username=identity.email,
        groups=(identity.role,),
        scopes=("local",),
        role=identity.role,
        token_use="access",
        provider="local",
        email_verified=True,
    )
