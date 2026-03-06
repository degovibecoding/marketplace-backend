from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.admin_auth import router as admin_auth_router

router = APIRouter(prefix="/v1")
router.include_router(admin_auth_router)
