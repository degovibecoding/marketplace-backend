"""Admin sellers API: list and create."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_admin
from app.core.db import get_session
from app.schemas import AdminSellerCreate, AdminSellerResponse
from app.schemas.common import Seller
from app.services.admin_seller_service import AdminSellerService

router = APIRouter(prefix="/admin/sellers", tags=["AdminSellers"])


def _seller_to_response(seller) -> AdminSellerResponse:
    """Map ORM Seller to AdminSellerResponse (same as Seller: id, name, rating)."""
    return Seller(id=seller.id, name=seller.name, rating=seller.rating)


@router.get("", response_model=list[AdminSellerResponse], status_code=status.HTTP_200_OK)
async def list_sellers(
    session: AsyncSession = Depends(get_session),
    _: None = Depends(get_current_admin),
) -> list[AdminSellerResponse]:
    """List all sellers (no pagination per contract)."""
    service = AdminSellerService()
    sellers = await service.list_sellers(session)
    return [_seller_to_response(s) for s in sellers]


@router.post("", response_model=AdminSellerResponse, status_code=status.HTTP_201_CREATED)
async def create_seller(
    body: AdminSellerCreate,
    session: AsyncSession = Depends(get_session),
    _: None = Depends(get_current_admin),
) -> AdminSellerResponse:
    """Create seller; rating validated 1-5."""
    service = AdminSellerService()
    async with session.begin():
        seller = await service.create_seller(session, body)
    return _seller_to_response(seller)
