"""Public API schemas: product list and details."""

from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import Money, Offer, ProductAttribute


class ProductListItem(BaseModel):
    """Single product in public list."""

    id: UUID
    name: str = Field(..., min_length=1)
    thumbnail_url: str = Field(..., description="URL to thumbnail image")
    price: Money
    stock: int = Field(..., ge=0)
    nearest_delivery_date: str = Field(..., description="Date YYYY-MM-DD")


class ProductDetails(BaseModel):
    """Product details with attributes and offers."""

    id: UUID
    name: str = Field(..., min_length=1)
    image_url: str = Field(..., description="URL to main image")
    attributes: list[ProductAttribute] = Field(default_factory=list)
    offers: list[Offer] = Field(default_factory=list)


class ProductListResponse(BaseModel):
    """Paginated list: items and next_cursor."""

    items: list[ProductListItem] = Field(default_factory=list)
    next_cursor: str | None = Field(None, description="Cursor for next page, null if no more")
