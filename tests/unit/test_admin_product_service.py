"""Unit tests for AdminProductService: update_product attribute replacement, upload_image orchestration."""

from __future__ import annotations

from decimal import Decimal
from uuid import uuid4

import pytest
from unittest.mock import AsyncMock

from app.core.exceptions import NotFoundError
from app.schemas.admin_products import AdminProductCreate, AdminProductUpdate
from app.schemas.common import Money, ProductAttribute
from app.services.admin_product_service import AdminProductService


@pytest.mark.asyncio
async def test_update_product_replaces_attributes_when_provided() -> None:
    """AdminProductService.update_product: when attributes in payload, replace_attributes is called."""
    product_id = uuid4()
    product = type("Product", (), {"id": product_id, "name": "P", "price_amount": Decimal("1")})()
    repo = AsyncMock()
    repo.get_admin_product = AsyncMock(return_value=product)
    repo.update_product = AsyncMock(return_value=product)
    repo.replace_attributes = AsyncMock()

    payload = AdminProductUpdate(
        name="Updated",
        attributes=[
            ProductAttribute(key="Color", value="Red"),
            ProductAttribute(key="Size", value="M"),
        ],
    )
    session = AsyncMock()
    service = AdminProductService(product_repo=repo)
    await service.update_product(session, product_id, payload)

    repo.replace_attributes.assert_called_once_with(
        session, product_id, [("Color", "Red"), ("Size", "M")]
    )
    repo.update_product.assert_called_once_with(session, product_id, name="Updated")


@pytest.mark.asyncio
async def test_upload_image_calls_upload_two_and_update_product() -> None:
    """upload_image: upload_two_with_rollback and update_product with new keys are called."""
    product_id = uuid4()
    product = type("Product", (), {"id": product_id})()
    repo = AsyncMock()
    repo.get_admin_product = AsyncMock(return_value=product)
    repo.update_product = AsyncMock(return_value=product)

    s3 = AsyncMock()
    s3.upload_two_with_rollback = AsyncMock()
    s3.build_public_url = lambda k: f"http://s3/{k}"

    service = AdminProductService(product_repo=repo, s3_client=s3)
    session = AsyncMock()
    image_url, thumb_url = await service.upload_image(
        session, product_id, b"orig", b"thumb", "image/jpeg"
    )

    s3.upload_two_with_rollback.assert_called_once()
    call = s3.upload_two_with_rollback.call_args[0]
    # (key1, content1, ct1, key2, content2, ct2)
    assert call[0].startswith(f"products/{product_id}/original/")
    assert call[3].startswith(f"products/{product_id}/thumb/")
    assert call[1] == b"orig"
    assert call[4] == b"thumb"
    repo.update_product.assert_called_once()
    assert repo.update_product.call_args[1]["image_object_key"] is not None
    assert repo.update_product.call_args[1]["thumbnail_object_key"] is not None
    assert image_url.startswith("http://s3/")
    assert thumb_url.startswith("http://s3/")


@pytest.mark.asyncio
async def test_upload_image_raises_not_found_when_product_missing() -> None:
    """upload_image raises NotFoundError when product does not exist."""
    repo = AsyncMock()
    repo.get_admin_product = AsyncMock(return_value=None)
    service = AdminProductService(product_repo=repo)
    session = AsyncMock()
    with pytest.raises(NotFoundError):
        await service.upload_image(session, uuid4(), b"x", b"y")
