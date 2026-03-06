"""Offer repository: data access for admin list and CRUD."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Offer


class OfferRepository:
    """Repository for offers. No commit/begin; caller manages transaction."""

    async def list_product_offers(
        self,
        session: AsyncSession,
        product_id: UUID,
    ) -> list[Offer]:
        """List offers for a product with seller loaded."""
        result = await session.execute(
            select(Offer)
            .where(Offer.product_id == product_id)
            .options(selectinload(Offer.seller))
        )
        return list(result.scalars().unique().all())

    async def create_offer(
        self,
        session: AsyncSession,
        product_id: UUID,
        seller_id: UUID,
        price_amount: Decimal,
        price_currency: str,
        delivery_date: date,
    ) -> Offer:
        """Create offer; session must be in transaction. Returns offer (id after flush)."""
        offer = Offer(
            product_id=product_id,
            seller_id=seller_id,
            price_amount=price_amount,
            price_currency=price_currency,
            delivery_date=delivery_date,
        )
        session.add(offer)
        await session.flush()
        return offer

    async def get_offer(
        self,
        session: AsyncSession,
        offer_id: UUID,
    ) -> Offer | None:
        """Get offer by id (optional: with seller loaded)."""
        result = await session.execute(
            select(Offer).where(Offer.id == offer_id).options(selectinload(Offer.seller))
        )
        return result.scalar_one_or_none()

    async def update_offer(
        self,
        session: AsyncSession,
        offer_id: UUID,
        *,
        seller_id: UUID | None = None,
        price_amount: Decimal | None = None,
        price_currency: str | None = None,
        delivery_date: date | None = None,
    ) -> Offer | None:
        """Update offer fields. Returns offer or None if not found."""
        result = await session.execute(select(Offer).where(Offer.id == offer_id))
        offer = result.scalar_one_or_none()
        if not offer:
            return None
        if seller_id is not None:
            offer.seller_id = seller_id
        if price_amount is not None:
            offer.price_amount = price_amount
        if price_currency is not None:
            offer.price_currency = price_currency
        if delivery_date is not None:
            offer.delivery_date = delivery_date
        await session.flush()
        return offer

    async def delete_offer(
        self,
        session: AsyncSession,
        offer_id: UUID,
    ) -> bool:
        """Delete offer. Returns True if deleted."""
        result = await session.execute(select(Offer).where(Offer.id == offer_id))
        offer = result.scalar_one_or_none()
        if not offer:
            return False
        await session.delete(offer)
        await session.flush()
        return True

    async def exists_for_product(
        self,
        session: AsyncSession,
        offer_id: UUID,
        product_id: UUID,
    ) -> bool:
        """Check that offer exists and belongs to the given product."""
        result = await session.execute(
            select(Offer.id).where(
                Offer.id == offer_id,
                Offer.product_id == product_id,
            )
        )
        return result.scalar_one_or_none() is not None