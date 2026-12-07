from typing import Literal

from pydantic import BaseModel, Field


class CancellationIn(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class AdminCancellationIn(BaseModel):
    reason: str = Field(min_length=5, max_length=500)


class BookingIn(BaseModel):
    # Se completa desde el token en la capa HTTP; se mantiene opcional para
    # llamadas internas y pruebas de servicio.
    customer_id: str | None = None
    quantity: int = Field(gt=0, le=300)
    kind: Literal["INDIVIDUAL", "PAREJA", "FAMILIAR", "ESCOLAR"] = "INDIVIDUAL"
