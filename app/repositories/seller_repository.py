"""Seller repository: data access for admin list and create."""

from __future__ import annotations

from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Seller


class SellerRepository:
    """Repository for sellers. No commit/begin; caller manages transaction."""

    async def list_sellers(self, session: AsyncSession) -> list[Seller]:
        """Return all sellers (no pagination per contract)."""
        result = await session.execute(select(Seller))
        return list(result.scalars().all())

    async def get_by_id(self, session: AsyncSession, seller_id: UUID) -> Seller | None:
        """Get seller by id."""
        result = await session.execute(select(Seller).where(Seller.id == seller_id))
        return result.scalar_one_or_none()

    async def create_seller(
        self,
        session: AsyncSession,
        name: str,
        rating: Decimal,
    ) -> Seller:
        """Create seller; session must be in transaction. Returns seller (id after flush)."""
        seller = Seller(name=name, rating=rating)
        session.add(seller)
        await session.flush()
        return seller
