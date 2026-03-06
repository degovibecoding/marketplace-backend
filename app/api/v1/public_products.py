"""Public API: product list and product details."""

from __future__ import annotations

from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.schemas import (
    Money,
    Offer,
    ProductAttribute,
    ProductDetails,
    ProductListItem,
    ProductListResponse,
)
from app.schemas.common import OffersSort, Seller
from app.services.public_catalog_service import PublicCatalogService

router = APIRouter(prefix="/public/products", tags=["Public"])

# Fallback paths for products without image (relative to bucket public base URL).
PLACEHOLDER_THUMB_PATH = "placeholders/thumb.jpg"
PLACEHOLDER_IMAGE_PATH = "placeholders/image.jpg"


def _placeholder_thumbnail_url(request: Request) -> str:
    base = request.app.state.settings.s3_public_base_url.rstrip("/")
    return f"{base}/{PLACEHOLDER_THUMB_PATH}"


def _placeholder_image_url(request: Request) -> str:
    base = request.app.state.settings.s3_public_base_url.rstrip("/")
    return f"{base}/{PLACEHOLDER_IMAGE_PATH}"


def _thumbnail_url(request: Request, product) -> str:
    if product.thumbnail_object_key:
        base = request.app.state.settings.s3_public_base_url.rstrip("/")
        return f"{base}/{product.thumbnail_object_key}"
    return _placeholder_thumbnail_url(request)


def _image_url(request: Request, product) -> str:
    if product.image_object_key:
        base = request.app.state.settings.s3_public_base_url.rstrip("/")
        return f"{base}/{product.image_object_key}"
    return _placeholder_image_url(request)


def _row_to_list_item(request: Request, product, nearest_delivery_date: date | None) -> ProductListItem:
    return ProductListItem(
        id=product.id,
        name=product.name,
        thumbnail_url=_thumbnail_url(request, product),
        price=Money(amount=product.price_amount, currency=product.price_currency),
        stock=product.stock,
        nearest_delivery_date=nearest_delivery_date.isoformat() if nearest_delivery_date else "",
    )


def _orm_offer_to_schema(offer) -> Offer:
    return Offer(
        id=offer.id,
        seller=Seller(
            id=offer.seller.id,
            name=offer.seller.name,
            rating=offer.seller.rating,
        ),
        price=Money(amount=offer.price_amount, currency=offer.price_currency),
        delivery_date=offer.delivery_date.isoformat(),
    )


@router.get("", response_model=ProductListResponse, status_code=status.HTTP_200_OK)
async def list_products(
    request: Request,
    session: AsyncSession = Depends(get_session),
    limit: int = Query(20, ge=1, le=100),
    cursor: str | None = None,
    offset: int | None = None,
) -> ProductListResponse:
    """List products for main page (pagination for infinite scroll)."""
    service = PublicCatalogService()
    rows, next_cursor = await service.list_products(session, limit=limit, cursor=cursor, offset=offset)
    items = [_row_to_list_item(request, p, nearest) for p, nearest in rows]
    return ProductListResponse(items=items, next_cursor=next_cursor)


@router.get("/{product_id}", response_model=ProductDetails, status_code=status.HTTP_200_OK)
async def get_product_details(
    request: Request,
    product_id: UUID,
    session: AsyncSession = Depends(get_session),
    offers_sort: OffersSort = OffersSort.PRICE,
) -> ProductDetails:
    """Get product details with attributes and offers."""
    service = PublicCatalogService()
    product, attributes, offers = await service.get_product_details(
        session, product_id=product_id, offers_sort=offers_sort.value
    )
    return ProductDetails(
        id=product.id,
        name=product.name,
        image_url=_image_url(request, product),
        attributes=[
            ProductAttribute(key=a.key, value=a.value) for a in attributes
        ],
        offers=[_orm_offer_to_schema(o) for o in offers],
    )
