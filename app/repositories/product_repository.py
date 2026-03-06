"""Product repository: data access for public list/details and admin CRUD."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import BadRequestError
from app.core.pagination import decode_cursor, encode_cursor
from app.models import Product, ProductAttribute
from app.models.offer import Offer


def _nearest_delivery_subquery():
    return (
        select(func.min(Offer.delivery_date))
        .where(Offer.product_id == Product.id)
        .scalar_subquery()
    )


class ProductRepository:
    """Repository for products and product_attributes. No commit/begin; caller manages transaction."""

    async def list_public_products(
        self,
        session: AsyncSession,
        limit: int,
        cursor: str | None = None,
        offset: int | None = None,
    ) -> tuple[list[tuple[Product, date | None]], str | None]:
        """
        List products for public catalog with nearest_delivery_date.
        Ordered by (created_at DESC, id DESC). Returns (rows, next_cursor).
        Raises BadRequestError if both cursor and offset are provided.
        """
        if cursor is not None and offset is not None:
            raise BadRequestError(
                "cursor and offset cannot be used together",
                details={"cursor": "use either cursor or offset for pagination"},
            )
        nearest = _nearest_delivery_subquery()
        stmt = (
            select(Product, nearest.label("nearest_delivery_date"))
            .order_by(Product.created_at.desc(), Product.id.desc())
        )
        if cursor:
            decoded = decode_cursor(cursor)
            if decoded:
                c_created_at, c_id = decoded
                stmt = stmt.where(
                    tuple_(Product.created_at, Product.id) < (c_created_at, c_id)
                )
        if offset is not None:
            stmt = stmt.offset(offset)
        stmt = stmt.limit(limit + 1)
        result = await session.execute(stmt)
        rows = result.all()
        has_more = len(rows) > limit
        if has_more:
            rows = rows[:limit]
        next_cursor = None
        if has_more and rows:
            last = rows[-1]
            product = last[0]
            next_cursor = encode_cursor(product.created_at, product.id)
        return ([(r[0], r[1]) for r in rows], next_cursor)

    async def get_public_product_details(
        self,
        session: AsyncSession,
        product_id: UUID,
        offers_sort: str,
    ) -> tuple[Product | None, list[ProductAttribute], list[Offer]]:
        """
        Load product, attributes, and offers (with seller) for details.
        offers_sort: 'price' | 'delivery_date'. Returns (product, attributes, offers).
        """
        result = await session.execute(select(Product).where(Product.id == product_id))
        product = result.scalar_one_or_none()
        if not product:
            return (None, [], [])

        attrs_result = await session.execute(
            select(ProductAttribute).where(ProductAttribute.product_id == product_id)
        )
        attributes = list(attrs_result.scalars().all())

        order_by = (
            (Offer.price_amount.asc(), Offer.id.asc())
            if offers_sort == "price"
            else (Offer.delivery_date.asc(), Offer.id.asc())
        )
        offers_result = await session.execute(
            select(Offer)
            .where(Offer.product_id == product_id)
            .options(selectinload(Offer.seller))
            .order_by(*order_by)
        )
        offers = list(offers_result.scalars().unique().all())
        return (product, attributes, offers)

    async def list_admin_products(
        self,
        session: AsyncSession,
        limit: int,
        cursor: str | None = None,
    ) -> tuple[list[Product], str | None]:
        """List products for admin with attributes loaded. Returns (items, next_cursor)."""
        stmt = (
            select(Product)
            .options(selectinload(Product.attributes))
            .order_by(Product.created_at.desc(), Product.id.desc())
        )
        if cursor:
            decoded = decode_cursor(cursor)
            if decoded:
                c_created_at, c_id = decoded
                stmt = stmt.where(
                    tuple_(Product.created_at, Product.id) < (c_created_at, c_id)
                )
        stmt = stmt.limit(limit + 1)
        result = await session.execute(stmt)
        products = list(result.scalars().unique().all())
        has_more = len(products) > limit
        if has_more:
            products = products[:limit]
        next_cursor = None
        if has_more and products:
            last = products[-1]
            next_cursor = encode_cursor(last.created_at, last.id)
        return (products, next_cursor)

    async def get_admin_product(
        self,
        session: AsyncSession,
        product_id: UUID,
    ) -> Product | None:
        """Get product by id with attributes for admin."""
        result = await session.execute(
            select(Product)
            .where(Product.id == product_id)
            .options(selectinload(Product.attributes))
        )
        return result.scalar_one_or_none()

    async def create_product(
        self,
        session: AsyncSession,
        name: str,
        price_amount: Decimal,
        price_currency: str,
        stock: int,
        image_object_key: str | None = None,
        thumbnail_object_key: str | None = None,
    ) -> Product:
        """Create product; session must be in transaction. Returns product (id after flush)."""
        product = Product(
            name=name,
            price_amount=price_amount,
            price_currency=price_currency,
            stock=stock,
            image_object_key=image_object_key,
            thumbnail_object_key=thumbnail_object_key,
        )
        session.add(product)
        await session.flush()
        return product

    async def update_product(
        self,
        session: AsyncSession,
        product_id: UUID,
        *,
        name: str | None = None,
        price_amount: Decimal | None = None,
        price_currency: str | None = None,
        stock: int | None = None,
        image_object_key: str | None = None,
        thumbnail_object_key: str | None = None,
    ) -> Product | None:
        """Update product scalar fields. Returns product or None if not found."""
        result = await session.execute(select(Product).where(Product.id == product_id))
        product = result.scalar_one_or_none()
        if not product:
            return None
        if name is not None:
            product.name = name
        if price_amount is not None:
            product.price_amount = price_amount
        if price_currency is not None:
            product.price_currency = price_currency
        if stock is not None:
            product.stock = stock
        if image_object_key is not None:
            product.image_object_key = image_object_key
        if thumbnail_object_key is not None:
            product.thumbnail_object_key = thumbnail_object_key
        await session.flush()
        return product

    async def delete_product(
        self,
        session: AsyncSession,
        product_id: UUID,
    ) -> bool:
        """Delete product (cascade removes attributes and offers). Returns True if deleted."""
        result = await session.execute(select(Product).where(Product.id == product_id))
        product = result.scalar_one_or_none()
        if not product:
            return False
        await session.delete(product)
        await session.flush()
        return True

    async def replace_attributes(
        self,
        session: AsyncSession,
        product_id: UUID,
        attributes: list[tuple[str, str]],
    ) -> None:
        """
        Replace all attributes for product: delete existing, add key/value pairs.
        Caller must commit the session to persist changes.
        """
        result = await session.execute(
            select(ProductAttribute).where(ProductAttribute.product_id == product_id)
        )
        for attr in result.scalars().all():
            await session.delete(attr)
        for key, value in attributes:
            session.add(ProductAttribute(product_id=product_id, key=key, value=value))
        await session.flush()
