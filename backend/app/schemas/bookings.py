from typing import Literal

from pydantic import BaseModel, Field


class BookingIn(BaseModel):
    customer_id: str
    quantity: int = Field(gt=0, le=300)
    kind: Literal["INDIVIDUAL", "PAREJA", "FAMILIAR", "ESCOLAR"] = "INDIVIDUAL"
