"""Public catalog: list products and product details."""

from __future__ import annotations

from datetime import date
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models import Product, ProductAttribute
from app.models.offer import Offer
from app.repositories import ProductRepository


class PublicCatalogService:
    """Orchestrates product list and details for public API. No auth."""

    def __init__(self, product_repo: ProductRepository | None = None) -> None:
        self._product_repo = product_repo or ProductRepository()

    async def list_products(
        self,
        session: AsyncSession,
        limit: int,
        cursor: str | None = None,
        offset: int | None = None,
    ) -> tuple[list[tuple[Product, date | None]], str | None]:
        """List products with nearest_delivery_date. Returns (rows, next_cursor)."""
        return await self._product_repo.list_public_products(
            session, limit=limit, cursor=cursor, offset=offset
        )

    async def get_product_details(
        self,
        session: AsyncSession,
        product_id: UUID,
        offers_sort: str,
    ) -> tuple[Product, list[ProductAttribute], list[Offer]]:
        """Load product, attributes, offers (with seller). Raises NotFoundError if product missing."""
        product, attributes, offers = await self._product_repo.get_public_product_details(
            session, product_id=product_id, offers_sort=offers_sort
        )
        if product is None:
            raise NotFoundError("Product not found", details={"product_id": str(product_id)})
        return (product, attributes, offers)
