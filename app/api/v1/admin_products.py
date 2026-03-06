"""Admin products API: CRUD and image upload."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, File, Query, Request, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_admin
from app.core.db import get_session
from app.core.exceptions import NotFoundError
from app.models import Product
from app.schemas import (
    AdminProductCreate,
    AdminProductListResponse,
    AdminProductResponse,
    AdminProductUpdate,
)
from app.schemas.common import Money, ProductAttribute
from app.services.admin_product_service import AdminProductService
from app.services.image_service import process_upload

router = APIRouter(prefix="/admin/products", tags=["AdminProducts"])


def _product_to_response(request: Request, product: Product) -> AdminProductResponse:
    """Map ORM product to AdminProductResponse with image URLs or null."""
    base = request.app.state.settings.s3_public_base_url.rstrip("/")
    image_url = f"{base}/{product.image_object_key}" if product.image_object_key else None
    thumbnail_url = f"{base}/{product.thumbnail_object_key}" if product.thumbnail_object_key else None
    return AdminProductResponse(
        id=product.id,
        name=product.name,
        price=Money(amount=product.price_amount, currency=product.price_currency),
        stock=product.stock,
        image_url=image_url,
        thumbnail_url=thumbnail_url,
        attributes=[ProductAttribute(key=a.key, value=a.value) for a in product.attributes],
    )


@router.get("", response_model=AdminProductListResponse, status_code=status.HTTP_200_OK)
async def list_admin_products(
    request: Request,
    session: AsyncSession = Depends(get_session),
    _: None = Depends(get_current_admin),
    limit: int = Query(50, ge=1, le=100),
    cursor: str | None = None,
) -> AdminProductListResponse:
    """List products for admin (cursor pagination)."""
    service = AdminProductService()
    products, next_cursor = await service.list_admin_products(session, limit=limit, cursor=cursor)
    items = [_product_to_response(request, p) for p in products]
    return AdminProductListResponse(items=items, next_cursor=next_cursor)


@router.post("", response_model=AdminProductResponse, status_code=status.HTTP_201_CREATED)
async def create_product(
    request: Request,
    body: AdminProductCreate,
    session: AsyncSession = Depends(get_session),
    _: None = Depends(get_current_admin),
) -> AdminProductResponse:
    """Create product; attributes in same transaction."""
    service = AdminProductService()
    async with session.begin():
        product = await service.create_product(session, body)
        product_id = product.id
    product = await service.get_admin_product(session, product_id)
    assert product is not None
    return _product_to_response(request, product)


@router.get("/{product_id}", response_model=AdminProductResponse, status_code=status.HTTP_200_OK)
async def get_admin_product(
    request: Request,
    product_id: UUID,
    session: AsyncSession = Depends(get_session),
    _: None = Depends(get_current_admin),
) -> AdminProductResponse:
    """Get product by id for admin."""
    service = AdminProductService()
    product = await service.get_admin_product(session, product_id)
    if product is None:
        raise NotFoundError("Product not found", details={"product_id": str(product_id)})
    return _product_to_response(request, product)


@router.put("/{product_id}", response_model=AdminProductResponse, status_code=status.HTTP_200_OK)
async def update_product(
    request: Request,
    product_id: UUID,
    body: AdminProductUpdate,
    session: AsyncSession = Depends(get_session),
    _: None = Depends(get_current_admin),
) -> AdminProductResponse:
    """Update product (only provided fields); if attributes provided, replace entirely."""
    service = AdminProductService()
    async with session.begin():
        product = await service.update_product(session, product_id, body)
    return _product_to_response(request, product)


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_product(
    product_id: UUID,
    session: AsyncSession = Depends(get_session),
    _: None = Depends(get_current_admin),
) -> None:
    """Delete product (cascade)."""
    service = AdminProductService()
    async with session.begin():
        await service.delete_product(session, product_id)


@router.post(
    "/{product_id}/image",
    status_code=status.HTTP_200_OK,
    response_model=dict,
)
async def upload_product_image(
    product_id: UUID,
    session: AsyncSession = Depends(get_session),
    _: None = Depends(get_current_admin),
    file: UploadFile = File(...),
) -> dict:
    """Upload product image: validate, generate thumbnail, upload to S3, update product."""
    content = await file.read()
    content_type = (file.content_type or "application/octet-stream").split(";")[0].strip()
    original_bytes, thumbnail_bytes = process_upload(content, content_type)
    service = AdminProductService()
    async with session.begin():
        image_url, thumbnail_url = await service.upload_image(
            session,
            product_id,
            original_bytes,
            thumbnail_bytes,
            content_type="image/jpeg",
        )
    return {"image_url": image_url, "thumbnail_url": thumbnail_url}
