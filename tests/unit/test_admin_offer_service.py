"""Unit tests for AdminOfferService: create_offer when seller does not exist -> NotFound."""

from __future__ import annotations

from decimal import Decimal
from uuid import uuid4

import pytest
from unittest.mock import AsyncMock

from app.core.exceptions import NotFoundError
from app.schemas.admin_offers import AdminOfferCreate
from app.schemas.common import Money
from app.services.admin_offer_service import AdminOfferService


@pytest.mark.asyncio
async def test_create_offer_raises_not_found_when_seller_missing() -> None:
    """create_offer raises NotFoundError when seller_id does not exist."""
    product_id = uuid4()
    product = type("Product", (), {"id": product_id})()
    offer = type("Offer", (), {"id": uuid4()})()

    product_repo = AsyncMock()
    product_repo.get_admin_product = AsyncMock(return_value=product)
    seller_repo = AsyncMock()
    seller_repo.get_by_id = AsyncMock(return_value=None)
    offer_repo = AsyncMock()
    offer_repo.create_offer = AsyncMock(return_value=offer)

    service = AdminOfferService(
        offer_repo=offer_repo,
        product_repo=product_repo,
        seller_repo=seller_repo,
    )
    payload = AdminOfferCreate(
        seller_id=uuid4(),
        price=Money(amount=Decimal("99"), currency="RUB"),
        delivery_date="2026-03-10",
    )
    session = AsyncMock()

    with pytest.raises(NotFoundError, match="Seller not found"):
        await service.create_offer(session, product_id, payload)

    offer_repo.create_offer.assert_not_called()
