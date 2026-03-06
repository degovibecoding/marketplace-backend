"""Pydantic schemas for API request/response."""

from app.schemas.admin_auth import AdminLoginRequest, AdminLoginResponse
from app.schemas.admin_offers import (
    AdminOfferCreate,
    AdminOfferResponse,
    AdminOfferUpdate,
)
from app.schemas.admin_products import (
    AdminProductCreate,
    AdminProductListResponse,
    AdminProductResponse,
    AdminProductUpdate,
)
from app.schemas.admin_sellers import AdminSellerCreate, AdminSellerResponse
from app.schemas.common import Money, Offer, OffersSort, ProductAttribute, Seller
from app.schemas.errors import ErrorResponse
from app.schemas.public_products import (
    ProductDetails,
    ProductListItem,
    ProductListResponse,
)

__all__ = [
    "AdminLoginRequest",
    "AdminLoginResponse",
    "AdminOfferCreate",
    "AdminOfferResponse",
    "AdminOfferUpdate",
    "AdminProductCreate",
    "AdminProductListResponse",
    "AdminProductResponse",
    "AdminProductUpdate",
    "AdminSellerCreate",
    "AdminSellerResponse",
    "ErrorResponse",
    "Money",
    "Offer",
    "OffersSort",
    "ProductAttribute",
    "ProductDetails",
    "ProductListItem",
    "ProductListResponse",
    "Seller",
]
