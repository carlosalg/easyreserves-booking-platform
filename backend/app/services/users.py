from uuid import uuid4

from fastapi import HTTPException

from app.core.identity import is_valid_email, normalize_email
from app.repositories import repositories, users_repo
from app.repositories.base import PersistenceBusyError, PersistenceConflictError
from app.schemas.auth import ProfileIn
from app.schemas.users import UserIn, UserUpdate

# Vista de cuenta para el usuario autenticado. Deja fuera documento, dirección
# y datos tributarios, que el prototipo no necesita en pantalla.
ACCOUNT_FIELDS = (
    "id",
    "name",
    "email",
    "role",
    "country",
    "department",
    "city",
    "zone",
    "bio",
    "avatar",
    "show_activity",
    "currency",
)


def account_view(user: dict) -> dict:
    return {key: user.get(key) for key in ACCOUNT_FIELDS}


def create_user(data: UserIn) -> dict:
    """Registra una cuenta y devuelve el registro almacenado.

    El correo se compara sin distinguir mayúsculas. El registro completo se
    conserva para la gestión interna; la respuesta HTTP se filtra con
    `account_view` para no devolver documento ni dirección.
    """

    item = data.model_dump()
    item["id"] = str(uuid4())
    try:
        with repositories.transaction() as tx:
            if tx.get_user_by_email(data.email):
                raise HTTPException(status_code=409, detail="El correo ya existe")
            item = tx.put_user(item, expected_version=None)
            tx.record_audit(
                "USER",
                item["id"],
                "USER_REGISTERED",
                item["id"],
                {"role": item["role"]},
            )
        return item
    except PersistenceConflictError as error:
        raise HTTPException(status_code=409, detail="El correo ya existe") from error
    except PersistenceBusyError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error


def get_account(user_id: str) -> dict:
    user = users_repo.get(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Cuenta no encontrada")
    return account_view(user)


def upsert_profile(
    subject: str,
    email_from_token: str | None,
    role: str,
    provider: str,
    data: ProfileIn,
    *,
    email_verified: bool = False,
) -> dict:
    """Crea o actualiza el perfil vinculado al sujeto autenticado.

    La identidad procede del token. Un correo solo se usa cuando el proveedor
    lo declara verificado. Nunca se vincula automaticamente una cuenta
    heredada por coincidencia de correo: esos casos requieren un proceso de
    recuperacion explicito.
    """

    if not subject:
        raise HTTPException(
            status_code=401,
            detail="El token no identifica un usuario",
        )

    email = normalize_email(email_from_token)
    usable_email = (
        bool(email) and email_verified is True and is_valid_email(email)
    )
    if email and not is_valid_email(email):
        email = ""

    item = data.model_dump()
    item["role"] = role
    item["auth_subject"] = subject
    item["auth_provider"] = provider
    item["cognito_sub"] = subject if provider == "cognito" else None

    try:
        with repositories.transaction() as tx:
            existing = tx.get_user_by_auth_subject(subject)

            if existing is None:
                if not usable_email:
                    raise HTTPException(
                        status_code=422,
                        detail=(
                            "La sesión no incluye un ID token con un correo "
                            "verificado; vuelve a iniciar sesión y verifica "
                            "la cuenta."
                        ),
                    )

                conflict = tx.get_user_by_email(email)
                if conflict is not None:
                    raise HTTPException(
                        status_code=409,
                        detail=(
                            "Ya existe una cuenta con este correo. "
                            "Inicia sesion con el mecanismo original o "
                            "solicita la recuperacion de la cuenta."
                        ),
                    )

                created = {
                    **item,
                    "id": str(uuid4()),
                    "email": email,
                }
                created = tx.put_user(created, expected_version=None)
                tx.record_audit(
                    "USER",
                    created["id"],
                    "PROFILE_CREATED",
                    created["id"],
                )
                return created

            previous_email = normalize_email(existing.get("email"))
            previous_subject = existing.get("auth_subject") or existing.get(
                "cognito_sub"
            )
            if usable_email and email != previous_email:
                conflict = tx.get_user_by_email(email)
                if conflict is not None and conflict.get("id") != existing["id"]:
                    raise HTTPException(
                        status_code=409,
                        detail=(
                            "El correo ya esta asociado a otra cuenta; "
                            "no se modifico el perfil."
                        ),
                    )
                item["email"] = email
            elif not usable_email:
                # Un correo no verificado nunca reemplaza al correo actual.
                item.pop("email", None)

            existing.update(item)
            if not usable_email:
                existing["email"] = previous_email or existing.get("email")
            existing = tx.put_user(
                existing,
                expected_version=int(existing.get("version", 0)),
                previous_email=previous_email,
                previous_auth_subject=previous_subject,
            )
            tx.record_audit(
                "USER",
                existing["id"],
                "PROFILE_UPSERTED",
                existing["id"],
            )
            return existing
    except PersistenceConflictError as error:
        raise HTTPException(
            status_code=409,
            detail=(
                "La identidad entro en conflicto con otra cuenta; "
                "no se realizo ningun cambio."
            ),
        ) from error
    except PersistenceBusyError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error


def update_account(user_id: str, data: UserUpdate) -> dict:
    changes = data.model_dump(exclude_unset=True)
    if "name" in changes and changes["name"] is not None:
        changes["name"] = changes["name"].strip()
    if "avatar" in changes and changes["avatar"] == "":
        changes["avatar"] = None
    if "zone" in changes and changes["zone"] == "":
        changes["zone"] = None
    if "bio" in changes and changes["bio"] is not None:
        changes["bio"] = changes["bio"].strip()

    try:
        with repositories.transaction() as tx:
            user = tx.get_user(user_id)
            if not user:
                raise HTTPException(status_code=404, detail="Cuenta no encontrada")
            previous_email = user.get("email", "")
            previous_subject = user.get("auth_subject") or user.get("cognito_sub")
            user.update(changes)
            user = tx.put_user(
                user,
                expected_version=int(user.get("version", 0)),
                previous_email=previous_email,
                previous_auth_subject=previous_subject,
            )
            tx.record_audit(
                "USER",
                user_id,
                "PROFILE_UPDATED",
                user_id,
                {"fields": sorted(changes)},
            )
            return account_view(user)
    except PersistenceConflictError as error:
        raise HTTPException(
            status_code=409,
            detail="La cuenta cambió mientras la editabas; vuelve a intentarlo.",
        ) from error
    except PersistenceBusyError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
