"""Shared API schemas: Money, ProductAttribute, Seller, Offer, enums."""

from __future__ import annotations

from decimal import Decimal
from enum import Enum
from uuid import UUID

from pydantic import BaseModel, Field, field_serializer, field_validator


class OffersSort(str, Enum):
    """Sort offers by price or delivery_date."""

    PRICE = "price"
    DELIVERY_DATE = "delivery_date"


class Money(BaseModel):
    """Price amount and currency. amount in code as Decimal, JSON as number with 2 decimals."""

    amount: Decimal = Field(..., gt=0)
    currency: str = Field(..., min_length=3, max_length=3)

    @field_validator("currency", mode="before")
    @classmethod
    def currency_uppercase(cls, v: str) -> str:
        if isinstance(v, str):
            return v.strip().upper()
        return v

    @field_serializer("amount")
    def serialize_amount(self, v: Decimal) -> float:
        return float(round(v, 2))


class ProductAttribute(BaseModel):
    """Key-value attribute for a product."""

    key: str = Field(..., min_length=1)
    value: str = Field(..., min_length=1)

    @field_validator("key", "value", mode="before")
    @classmethod
    def trim_str(cls, v: str) -> str:
        if isinstance(v, str):
            return v.strip()
        return v


class Seller(BaseModel):
    """Seller with id, name, rating (1-5)."""

    id: UUID
    name: str = Field(..., min_length=1)
    rating: Decimal = Field(..., ge=1, le=5)

    @field_validator("name", mode="before")
    @classmethod
    def trim_name(cls, v: str) -> str:
        if isinstance(v, str):
            return v.strip()
        return v


class Offer(BaseModel):
    """Offer with nested seller, price, delivery_date."""

    id: UUID
    seller: Seller
    price: Money
    delivery_date: str  # date as YYYY-MM-DD
