from pydantic import BaseModel, Field


class ReviewIn(BaseModel):
    customer_id: str
    stars: int = Field(ge=1, le=5)
    comment: str = Field(default="", max_length=1200)
