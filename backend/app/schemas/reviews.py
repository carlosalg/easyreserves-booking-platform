from pydantic import BaseModel, Field


class ReviewIn(BaseModel):
    # Se completa desde el token en la capa HTTP; se mantiene opcional para
    # llamadas internas y pruebas de servicio.
    customer_id: str | None = None
    stars: int = Field(ge=1, le=5)
    comment: str = Field(default="", max_length=1200)
