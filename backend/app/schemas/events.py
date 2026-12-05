from datetime import datetime

from pydantic import BaseModel, Field


class EventIn(BaseModel):
    company_id: str
    title: str
    category: str
    date: datetime
    city: str
    country: str | None = None
    country_code: str | None = None
    department: str | None = None
    region: str | None = None
    region_code: str | None = None
    county: str | None = None
    zone: str | None = None
    price: float = Field(ge=0)
    currency: str = "COP"
    capacity: int = Field(gt=0)
    description: str = ""
    image: str | None = None
