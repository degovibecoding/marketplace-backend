"""Admin product service: CRUD and image upload orchestration."""

from __future__ import annotations

import uuid
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import NotFoundError
from app.integrations.s3_client import S3Client
from app.models import Product
from app.repositories import ProductRepository
from app.schemas.admin_products import AdminProductCreate, AdminProductUpdate


class AdminProductService:
    """Orchestrates product CRUD and image upload. Uses repo + S3."""

    def __init__(
        self,
        product_repo: ProductRepository | None = None,
        s3_client: S3Client | None = None,
    ) -> None:
        self._product_repo = product_repo or ProductRepository()
        self._s3 = s3_client or S3Client(settings=get_settings())

    async def list_admin_products(
        self,
        session: AsyncSession,
        limit: int,
        cursor: str | None = None,
    ) -> tuple[list[Product], str | None]:
        """List products for admin with attributes. Returns (items, next_cursor)."""
        return await self._product_repo.list_admin_products(session, limit=limit, cursor=cursor)

    async def get_admin_product(
        self,
        session: AsyncSession,
        product_id: UUID,
    ) -> Product | None:
        """Get product by id with attributes for admin."""
        return await self._product_repo.get_admin_product(session, product_id)

    async def create_product(
        self,
        session: AsyncSession,
        payload: AdminProductCreate,
    ) -> Product:
        """Create product and attributes in one transaction. Returns product (with id after flush)."""
        product = await self._product_repo.create_product(
            session,
            name=payload.name,
            price_amount=payload.price.amount,
            price_currency=payload.price.currency,
            stock=payload.stock,
        )
        if payload.attributes:
            attrs = [(a.key, a.value) for a in payload.attributes]
            await self._product_repo.replace_attributes(session, product.id, attrs)
        return product

    async def update_product(
        self,
        session: AsyncSession,
        product_id: UUID,
        payload: AdminProductUpdate,
    ) -> Product:
        """Update only provided fields. If attributes provided, replace entirely. Raises NotFoundError."""
        product = await self._product_repo.get_admin_product(session, product_id)
        if product is None:
            raise NotFoundError("Product not found", details={"product_id": str(product_id)})
        kwargs: dict = {}
        if payload.name is not None:
            kwargs["name"] = payload.name
        if payload.price is not None:
            kwargs["price_amount"] = payload.price.amount
            kwargs["price_currency"] = payload.price.currency
        if payload.stock is not None:
            kwargs["stock"] = payload.stock
        if kwargs:
            await self._product_repo.update_product(session, product_id, **kwargs)
        if payload.attributes is not None:
            attrs = [(a.key, a.value) for a in payload.attributes]
            await self._product_repo.replace_attributes(session, product_id, attrs)
        updated = await self._product_repo.get_admin_product(session, product_id)
        assert updated is not None
        return updated

    async def delete_product(self, session: AsyncSession, product_id: UUID) -> None:
        """Delete product (cascade). S3 cleanup best-effort after delete."""
        product = await self._product_repo.get_admin_product(session, product_id)
        if product is None:
            raise NotFoundError("Product not found", details={"product_id": str(product_id)})
        image_key = product.image_object_key
        thumb_key = product.thumbnail_object_key
        deleted = await self._product_repo.delete_product(session, product_id)
        if not deleted:
            raise NotFoundError("Product not found", details={"product_id": str(product_id)})
        if image_key:
            await self._s3.delete_object(image_key)
        if thumb_key and thumb_key != image_key:
            await self._s3.delete_object(thumb_key)

    async def upload_image(
        self,
        session: AsyncSession,
        product_id: UUID,
        original_bytes: bytes,
        thumbnail_bytes: bytes,
        content_type: str = "image/jpeg",
    ) -> tuple[str, str]:
        """
        Upload original and thumbnail to S3 (rollback first on second failure), update product keys.
        Returns (image_url, thumbnail_url). Raises NotFoundError if product missing.
        """
        product = await self._product_repo.get_admin_product(session, product_id)
        if product is None:
            raise NotFoundError("Product not found", details={"product_id": str(product_id)})
        suffix = ".jpg" if "jpeg" in content_type or "jpg" in content_type else ".png"
        uid = str(uuid.uuid4())
        orig_key = f"products/{product_id}/original/{uid}{suffix}"
        thumb_key = f"products/{product_id}/thumb/{uid}{suffix}"
        await self._s3.upload_two_with_rollback(
            orig_key, original_bytes, content_type,
            thumb_key, thumbnail_bytes, content_type,
        )
        await self._product_repo.update_product(
            session,
            product_id,
            image_object_key=orig_key,
            thumbnail_object_key=thumb_key,
        )
        image_url = self._s3.build_public_url(orig_key)
        thumbnail_url = self._s3.build_public_url(thumb_key)
        return (image_url, thumbnail_url)
