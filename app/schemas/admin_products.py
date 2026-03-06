"""Admin product create/update/response schemas."""

from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import Money, ProductAttribute


class AdminProductCreate(BaseModel):
    """Create product: name, price, stock; attributes optional."""

    name: str = Field(..., min_length=1)
    price: Money
    stock: int = Field(..., ge=0)
    attributes: list[ProductAttribute] = Field(default_factory=list)

    @field_validator("name", mode="before")
    @classmethod
    def trim_name(cls, v: str) -> str:
        if isinstance(v, str):
            return v.strip()
        return v


class AdminProductUpdate(BaseModel):
    """Partial update: all fields optional, only provided fields are updated."""

    name: str | None = Field(None, min_length=1)
    price: Money | None = None
    stock: int | None = Field(None, ge=0)
    attributes: list[ProductAttribute] | None = None

    @field_validator("name", mode="before")
    @classmethod
    def trim_name(cls, v: str | None) -> str | None:
        if v is None:
            return None
        if isinstance(v, str):
            return v.strip() or None
        return v


class AdminProductResponse(BaseModel):
    """Admin product with image URLs and attributes."""

    id: UUID
    name: str = Field(..., min_length=1)
    price: Money
    stock: int = Field(..., ge=0)
    image_url: str | None = Field(None, description="URL to main image")
    thumbnail_url: str | None = Field(None, description="URL to thumbnail")
    attributes: list[ProductAttribute] = Field(default_factory=list)


class AdminProductListResponse(BaseModel):
    """Paginated admin product list."""

    items: list[AdminProductResponse] = Field(default_factory=list)
    next_cursor: str | None = None
