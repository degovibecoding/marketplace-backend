"""Admin offer create/update/response schemas."""

from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import Money


class AdminOfferCreate(BaseModel):
    """Create offer: seller_id, price, delivery_date."""

    seller_id: UUID
    price: Money
    delivery_date: str = Field(..., description="Date YYYY-MM-DD")


class AdminOfferUpdate(BaseModel):
    """Partial update: seller_id, price, delivery_date optional."""

    seller_id: UUID | None = None
    price: Money | None = None
    delivery_date: str | None = None


class AdminOfferResponse(BaseModel):
    """Offer response with ids and price, delivery_date."""

    id: UUID
    product_id: UUID
    seller_id: UUID
    price: Money
    delivery_date: str = Field(..., description="Date YYYY-MM-DD")
