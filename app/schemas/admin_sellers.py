"""Admin seller create/response schemas."""

from __future__ import annotations

from decimal import Decimal

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import Seller


class AdminSellerCreate(BaseModel):
    """Create seller: name and rating (1-5)."""

    name: str = Field(..., min_length=1)
    rating: Decimal = Field(..., ge=1, le=5)

    @field_validator("name", mode="before")
    @classmethod
    def trim_name(cls, v: str) -> str:
        if isinstance(v, str):
            return v.strip()
        return v


# AdminSellerResponse is the same as Seller per contract (id, name, rating).
AdminSellerResponse = Seller
