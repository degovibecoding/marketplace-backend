"""Admin offers API: list by product, create, update, delete."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_admin
from app.core.db import get_session
from app.schemas import AdminOfferCreate, AdminOfferResponse, AdminOfferUpdate
from app.schemas.common import Money
from app.services.admin_offer_service import AdminOfferService

router = APIRouter(prefix="/admin", tags=["AdminOffers"])


def _offer_to_response(offer) -> AdminOfferResponse:
    """Map ORM Offer to AdminOfferResponse."""
    return AdminOfferResponse(
        id=offer.id,
        product_id=offer.product_id,
        seller_id=offer.seller_id,
        price=Money(amount=offer.price_amount, currency=offer.price_currency),
        delivery_date=offer.delivery_date.isoformat(),
    )


@router.get(
    "/products/{product_id}/offers",
    response_model=list[AdminOfferResponse],
    status_code=status.HTTP_200_OK,
)
async def list_product_offers(
    product_id: UUID,
    session: AsyncSession = Depends(get_session),
    _: None = Depends(get_current_admin),
) -> list[AdminOfferResponse]:
    """List offers for product. 404 if product not found."""
    service = AdminOfferService()
    offers = await service.list_offers(session, product_id)
    return [_offer_to_response(o) for o in offers]


@router.post(
    "/products/{product_id}/offers",
    response_model=AdminOfferResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_offer(
    product_id: UUID,
    body: AdminOfferCreate,
    session: AsyncSession = Depends(get_session),
    _: None = Depends(get_current_admin),
) -> AdminOfferResponse:
    """Create offer for product. 404 if product or seller not found."""
    service = AdminOfferService()
    async with session.begin():
        offer = await service.create_offer(session, product_id, body)
    return _offer_to_response(offer)


@router.put(
    "/offers/{offer_id}",
    response_model=AdminOfferResponse,
    status_code=status.HTTP_200_OK,
)
async def update_offer(
    offer_id: UUID,
    body: AdminOfferUpdate,
    session: AsyncSession = Depends(get_session),
    _: None = Depends(get_current_admin),
) -> AdminOfferResponse:
    """Update offer (partial). 404 if offer or new seller not found."""
    service = AdminOfferService()
    async with session.begin():
        offer = await service.update_offer(session, offer_id, body)
    return _offer_to_response(offer)


@router.delete("/offers/{offer_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_offer(
    offer_id: UUID,
    session: AsyncSession = Depends(get_session),
    _: None = Depends(get_current_admin),
) -> None:
    """Delete offer. 404 if not found."""
    service = AdminOfferService()
    async with session.begin():
        await service.delete_offer(session, offer_id)
