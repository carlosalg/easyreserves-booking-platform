from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.auth import COGNITO_ID_TOKEN_HEADER, Principal, verify_token
from app.repositories import repositories, users_repo
from app.repositories.base import PersistenceConflictError
from app.services.idempotency import validate_key

_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthContext:
    principal: Principal
    account: dict


def get_principal(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    id_token: str | None = Header(
        default=None,
        alias=COGNITO_ID_TOKEN_HEADER,
        description=(
            "ID token de Cognito, validado y con el mismo sub que el access "
            "token. Solo aporta atributos de identidad; no autoriza por sí solo."
        ),
    ),
) -> Principal:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sesión requerida",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return verify_token(credentials.credentials, id_token)


def get_current_account(principal: Principal = Depends(get_principal)) -> AuthContext:
    # El repositorio resuelve ambos vínculos: `auth_subject` y el antiguo
    # `cognito_sub`.
    account = users_repo.get_by_auth_subject(principal.subject)
    if not account:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Perfil no configurado para esta cuenta",
        )
    if account.get("role") != principal.role:
        try:
            with repositories.transaction() as tx:
                current = tx.get_user(account["id"])
                if current and current.get("role") != principal.role:
                    previous_email = current.get("email", "")
                    previous_subject = current.get("auth_subject") or current.get(
                        "cognito_sub"
                    )
                    current["role"] = principal.role
                    current = tx.put_user(
                        current,
                        expected_version=int(current.get("version", 0)),
                        previous_email=previous_email,
                        previous_auth_subject=previous_subject,
                    )
                if current:
                    account = current
        except PersistenceConflictError:
            # Otro proceso ya sincronizó el rol; se relee sin sobrescribir.
            account = users_repo.get(account["id"]) or account
    return AuthContext(principal=principal, account=account)


def require_idempotency_key(
    idempotency_key: str | None = Header(
        default=None,
        alias="Idempotency-Key",
        description="Clave única de la operación para reintentos seguros.",
    ),
) -> str:
    return validate_key(idempotency_key)


def require_client(
    context: AuthContext = Depends(get_current_account),
) -> AuthContext:
    if context.principal.role != "CLIENT":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Se requiere una cuenta de cliente",
        )
    return context


def require_company(
    context: AuthContext = Depends(get_current_account),
) -> AuthContext:
    if context.principal.role != "COMPANY":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Se requiere una cuenta de empresa",
        )
    return context


def require_admin(
    context: AuthContext = Depends(get_current_account),
) -> AuthContext:
    if context.principal.role != "ADMIN":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Se requiere una cuenta administrativa",
        )
    return context


def ensure_self_or_admin(context: AuthContext, user_id: str) -> None:
    if context.principal.role == "ADMIN":
        return
    if context.account["id"] != user_id:
        # 404 evita confirmar la existencia de un recurso ajeno.
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recurso no encontrado")


def ensure_company_access(context: AuthContext, company_id: str) -> None:
    if context.principal.role == "ADMIN":
        return
    if context.principal.role != "COMPANY" or context.account["id"] != company_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tienes acceso a esta empresa",
        )


def ensure_booking_access(context: AuthContext, booking: dict) -> None:
    if context.principal.role == "ADMIN":
        return
    account_id = context.account["id"]
    if account_id not in {booking.get("customer_id"), booking.get("company_id")}:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Reserva no encontrada",
        )
