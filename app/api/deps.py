"""FastAPI dependencies: session, settings, auth."""

from __future__ import annotations

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import get_settings
from app.core.exceptions import UnauthorizedError
from app.services.auth_service import AdminPrincipal, AuthService

security_scheme = HTTPBearer(auto_error=False)


def _get_settings(request: Request):
    return getattr(request.app.state, "settings", None) or get_settings()


async def get_current_admin(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(security_scheme),
) -> AdminPrincipal:
    """
    Extract Bearer token and verify; return AdminPrincipal.
    Raises UnauthorizedError if missing or invalid.
    """
    if credentials is None:
        raise UnauthorizedError("Missing or invalid authorization header")
    settings = _get_settings(request)
    auth_service = AuthService(settings=settings)
    return auth_service.verify_access_token(credentials.credentials)
