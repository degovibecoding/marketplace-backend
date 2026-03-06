"""Admin auth: login endpoint and protected me (for testing auth)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, status

from app.api.deps import get_current_admin
from app.schemas import AdminLoginRequest, AdminLoginResponse
from app.services.auth_service import AdminPrincipal, AuthService

router = APIRouter(prefix="/admin/auth", tags=["AdminAuth"])


def _auth_service(request: Request) -> AuthService:
    settings = getattr(request.app.state, "settings", None)
    return AuthService(settings=settings)


@router.post(
    "/login",
    response_model=AdminLoginResponse,
    status_code=status.HTTP_200_OK,
)
async def admin_login(
    body: AdminLoginRequest,
    request: Request,
    auth_service: AuthService = Depends(_auth_service),
) -> AdminLoginResponse:
    """Admin login: verify username/password, return bearer token."""
    access_token = auth_service.login(body.username, body.password)
    return AdminLoginResponse(access_token=access_token, token_type="bearer")


@router.get("/me")
async def admin_me(principal: AdminPrincipal = Depends(get_current_admin)) -> dict:
    """Current admin (for testing Bearer auth). Returns sub."""
    return {"sub": principal.sub}
