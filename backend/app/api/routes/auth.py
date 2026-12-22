from fastapi import APIRouter, Depends

from app.api.deps import AuthContext, get_current_account, get_principal
from app.core.auth import Principal
from app.schemas.auth import ProfileIn
from app.services import users as users_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/me")
def me(context: AuthContext = Depends(get_current_account)) -> dict:
    """Perfil local del usuario autenticado.

    La identidad sale del token de Cognito; el frontend no puede elegirla.
    """

    return users_service.account_view(context.account)


@router.post("/profile")
def sync_profile(
    data: ProfileIn,
    principal: Principal = Depends(get_principal),
) -> dict:
    """Completa el perfil local después del registro o inicio de sesión.

    No acepta rol, correo ni identificador: se derivan del token validado.
    """

    account = users_service.upsert_profile(
        subject=principal.subject,
        email_from_token=principal.email,
        role=principal.role,
        provider=principal.provider,
        data=data,
        email_verified=principal.email_verified,
    )
    return users_service.account_view(account)
