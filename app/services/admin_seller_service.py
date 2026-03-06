"""Admin seller service: list and create."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Seller
from app.repositories import SellerRepository
from app.schemas.admin_sellers import AdminSellerCreate


class AdminSellerService:
    """Orchestrates seller list and create."""

    def __init__(self, seller_repo: SellerRepository | None = None) -> None:
        self._seller_repo = seller_repo or SellerRepository()

    async def list_sellers(self, session: AsyncSession) -> list[Seller]:
        """Return all sellers."""
        return await self._seller_repo.list_sellers(session)

    async def create_seller(
        self,
        session: AsyncSession,
        payload: AdminSellerCreate,
    ) -> Seller:
        """Create seller. Returns seller (with id after flush)."""
        return await self._seller_repo.create_seller(
            session,
            name=payload.name,
            rating=payload.rating,
        )
