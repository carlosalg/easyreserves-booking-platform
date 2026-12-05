from pydantic import BaseModel, Field


class ExpenseIn(BaseModel):
    description: str = Field(min_length=1, max_length=200)
    amount: float = Field(gt=0)
    currency: str | None = None
