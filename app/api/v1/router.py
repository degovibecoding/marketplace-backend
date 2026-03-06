from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.admin_auth import router as admin_auth_router
from app.api.v1.admin_offers import router as admin_offers_router
from app.api.v1.admin_products import router as admin_products_router
from app.api.v1.admin_sellers import router as admin_sellers_router
from app.api.v1.public_products import router as public_products_router

router = APIRouter(prefix="/v1")
router.include_router(admin_auth_router)
router.include_router(admin_products_router)
router.include_router(admin_sellers_router)
router.include_router(admin_offers_router)
router.include_router(public_products_router)
