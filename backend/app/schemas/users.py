from typing import Literal

from pydantic import BaseModel, Field


class UserUpdate(BaseModel):
    """Campos editables del perfil.

    No incluye correo, documento, dirección ni rol: cambiarlos exige un flujo de
    verificación que este prototipo no tiene.
    """

    name: str | None = Field(default=None, min_length=2, max_length=120)
    bio: str | None = Field(default=None, max_length=1200)
    avatar: str | None = Field(default=None, max_length=500)
    zone: str | None = Field(default=None, max_length=120)
    show_activity: bool | None = None


class UserIn(BaseModel):
    name: str
    email: str
    role: Literal["CLIENT", "COMPANY"]
    country: str
    country_code: str | None = None
    department: str
    region: str | None = None
    region_code: str | None = None
    county: str | None = None
    county_code: str | None = None
    city: str
    zone: str | None = None
    address: str | None = None
    document_type: str | None = None
    document_number: str | None = None
    bio: str = ""
    avatar: str | None = None
    show_activity: bool = False
    owner_name: str | None = None
    tax_id: str | None = None
    currency: str = "COP"
