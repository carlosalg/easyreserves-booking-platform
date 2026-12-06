from fastapi import APIRouter, HTTPException, status

from app.core.config import settings
from app.core.local_auth import (
    identity_for_key,
    issue_local_token,
    public_identities,
)
from app.schemas.local_auth import LocalLoginIn

router = APIRouter(prefix="/auth/local", tags=["local-auth"])


def _require_local() -> None:
    if not settings.is_local_development:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No encontrado")


@router.get("/identities")
def local_identities() -> list[dict]:
    _require_local()
    return public_identities()


@router.post("/login")
def local_login(data: LocalLoginIn) -> dict:
    _require_local()
    identity = identity_for_key(data.identity)
    if identity is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No encontrado")

    token = issue_local_token(identity)
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": settings.local_auth_ttl_minutes * 60,
        "identity": {
            "key": identity.key,
            "role": identity.role,
            "name": identity.name,
            "email": identity.email,
        },
    }
