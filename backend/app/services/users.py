from uuid import uuid4

from fastapi import HTTPException

from app.repositories import users_repo
from app.schemas.users import UserIn, UserUpdate

# Vista de cuenta para el propietario de la sesión local. Deja fuera documento,
# dirección y datos tributarios, que el prototipo no necesita en pantalla.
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

    if any(user["email"].lower() == data.email.lower() for user in users_repo.all()):
        raise HTTPException(status_code=409, detail="El correo ya existe")
    item = data.model_dump()
    item["id"] = str(uuid4())
    users_repo.put(item["id"], item)
    return item


def get_account(user_id: str) -> dict:
    user = users_repo.get(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Cuenta no encontrada")
    return account_view(user)


def update_account(user_id: str, data: UserUpdate) -> dict:
    user = users_repo.get(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Cuenta no encontrada")

    changes = data.model_dump(exclude_unset=True)
    if "name" in changes and changes["name"] is not None:
        changes["name"] = changes["name"].strip()
    if "avatar" in changes and changes["avatar"] == "":
        changes["avatar"] = None
    if "zone" in changes and changes["zone"] == "":
        changes["zone"] = None
    if "bio" in changes and changes["bio"] is not None:
        changes["bio"] = changes["bio"].strip()

    user.update(changes)
    users_repo.put(user_id, user)
    return account_view(user)
