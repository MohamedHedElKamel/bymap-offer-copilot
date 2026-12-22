from datetime import date
from typing import Literal
from pydantic import BaseModel

TODO = "to complete"
Missing = Literal["to complete"]


class Shop(BaseModel):
    name: str
    category: str
    city: str


class Fact(BaseModel):
    value: str
    evidence: str  # exact quote from the owner's words


class Posts(BaseModel):
    fr: str
    ar: str
    derja: str


class Draft(BaseModel):
    """What the model returns. Not trusted until checked."""
    title: str
    products: list[str]
    price: Fact | None
    discount: Fact | None
    start_phrase: str | None
    end_phrase: str | None
    conditions: list[Fact]
    posts: Posts


class Offer(BaseModel):
    """What the shop owner reviews."""
    title: str
    products: list[str]
    price: float | Missing | None
    discount: str | None
    start_date: date | Missing
    end_date: date | Missing
    conditions: list[str] | Missing
