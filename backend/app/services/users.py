from uuid import uuid4

from fastapi import HTTPException

from app.repositories import users_repo
from app.schemas.users import UserIn


def create_user(data: UserIn) -> dict:
    """Registra una cuenta y devuelve el registro almacenado.

    El correo se compara sin distinguir mayúsculas. El registro completo se
    conserva para la gestión interna; la respuesta HTTP debe filtrarse en una
    tarea aparte (ver docs/STATUS.md).
    """

    if any(user["email"].lower() == data.email.lower() for user in users_repo.all()):
        raise HTTPException(status_code=409, detail="El correo ya existe")
    item = data.model_dump()
    item["id"] = str(uuid4())
    users_repo.put(item["id"], item)
    return item
