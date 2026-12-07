from datetime import datetime

from pydantic import BaseModel, Field


class EventIn(BaseModel):
    # Se completa desde el token en la capa HTTP; se mantiene opcional para
    # llamadas internas y pruebas de servicio.
    company_id: str | None = None
    title: str
    category: str
    # `date` es el alias heredado del inicio. Los eventos nuevos usan
    # `starts_at`, `ends_at` y `timezone`.
    date: datetime | None = None
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    timezone: str | None = None
    city: str
    country: str | None = None
    country_code: str | None = None
    department: str | None = None
    region: str | None = None
    region_code: str | None = None
    county: str | None = None
    zone: str | None = None
    price: float = Field(ge=0, allow_inf_nan=False)
    currency: str = "COP"
    capacity: int = Field(gt=0)
    description: str = ""
    image: str | None = None
