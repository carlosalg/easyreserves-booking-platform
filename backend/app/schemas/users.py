from typing import Literal

from pydantic import BaseModel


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
