from pydantic import BaseModel, Field


class ProfileIn(BaseModel):
    """Datos de perfil que completa un usuario ya autenticado.

    No incluye correo, rol, identificador ni sujeto externo: esos valores se
    derivan del token validado por el backend.
    """

    name: str = Field(min_length=2, max_length=120)
    country: str = Field(min_length=1, max_length=120)
    department: str = Field(min_length=1, max_length=120)
    city: str = Field(min_length=1, max_length=120)
    zone: str | None = Field(default=None, max_length=120)
    bio: str = Field(default="", max_length=1200)
    avatar: str | None = Field(default=None, max_length=500)
    show_activity: bool = False
    owner_name: str | None = Field(default=None, max_length=120)
    tax_id: str | None = Field(default=None, max_length=60)
    currency: str = Field(default="COP", max_length=10)
