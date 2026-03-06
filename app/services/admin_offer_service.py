"""Admin offer service: list, create, update, delete with existence checks."""

from __future__ import annotations

from datetime import date
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models import Offer
from app.repositories import OfferRepository, ProductRepository, SellerRepository
from app.schemas.admin_offers import AdminOfferCreate, AdminOfferUpdate


class AdminOfferService:
    """Orchestrates offer CRUD. Verifies product and seller exist when needed."""

    def __init__(
        self,
        offer_repo: OfferRepository | None = None,
        product_repo: ProductRepository | None = None,
        seller_repo: SellerRepository | None = None,
    ) -> None:
        self._offer_repo = offer_repo or OfferRepository()
        self._product_repo = product_repo or ProductRepository()
        self._seller_repo = seller_repo or SellerRepository()

    async def list_offers(self, session: AsyncSession, product_id: UUID) -> list[Offer]:
        """List offers for product. Raises NotFoundError if product missing."""
        product = await self._product_repo.get_admin_product(session, product_id)
        if product is None:
            raise NotFoundError("Product not found", details={"product_id": str(product_id)})
        return await self._offer_repo.list_product_offers(session, product_id)

    async def create_offer(
        self,
        session: AsyncSession,
        product_id: UUID,
        payload: AdminOfferCreate,
    ) -> Offer:
        """Create offer. Raises NotFoundError if product or seller missing."""
        product = await self._product_repo.get_admin_product(session, product_id)
        if product is None:
            raise NotFoundError("Product not found", details={"product_id": str(product_id)})
        seller = await self._seller_repo.get_by_id(session, payload.seller_id)
        if seller is None:
            raise NotFoundError("Seller not found", details={"seller_id": str(payload.seller_id)})
        delivery = date.fromisoformat(payload.delivery_date)
        return await self._offer_repo.create_offer(
            session,
            product_id=product_id,
            seller_id=payload.seller_id,
            price_amount=payload.price.amount,
            price_currency=payload.price.currency,
            delivery_date=delivery,
        )

    async def update_offer(
        self,
        session: AsyncSession,
        offer_id: UUID,
        payload: AdminOfferUpdate,
    ) -> Offer:
        """Update offer. If seller_id passed, verify it exists. Raises NotFoundError if offer missing."""
        offer = await self._offer_repo.get_offer(session, offer_id)
        if offer is None:
            raise NotFoundError("Offer not found", details={"offer_id": str(offer_id)})
        if payload.seller_id is not None:
            seller = await self._seller_repo.get_by_id(session, payload.seller_id)
            if seller is None:
                raise NotFoundError("Seller not found", details={"seller_id": str(payload.seller_id)})
        delivery = date.fromisoformat(payload.delivery_date) if payload.delivery_date else None
        updated = await self._offer_repo.update_offer(
            session,
            offer_id,
            seller_id=payload.seller_id,
            price_amount=payload.price.amount if payload.price else None,
            price_currency=payload.price.currency if payload.price else None,
            delivery_date=delivery,
        )
        if updated is None:
            raise NotFoundError("Offer not found", details={"offer_id": str(offer_id)})
        return updated

    async def delete_offer(self, session: AsyncSession, offer_id: UUID) -> None:
        """Delete offer. Raises NotFoundError if offer missing."""
        deleted = await self._offer_repo.delete_offer(session, offer_id)
        if not deleted:
            raise NotFoundError("Offer not found", details={"offer_id": str(offer_id)})
