"""Unit tests for AuthService: JWT generation, token verification, expired reject."""

from __future__ import annotations

from datetime import datetime, timezone, timedelta

import jwt
import pytest
from pwdlib import PasswordHash
from pwdlib.hashers.bcrypt import BcryptHasher

from app.core.config import clear_settings_cache, get_settings
from app.core.exceptions import UnauthorizedError
from app.services.auth_service import (
    JWT_ALGORITHM,
    JWT_TYPE_ACCESS,
    AuthService,
    AdminPrincipal,
)

from tests.conftest import DEFAULT_ENV

# Bcrypt hash of "admin" for tests (generated with BcryptHasher).
ADMIN_PASSWORD_BCRYPT = "$2b$12$pqchg5O2.ziZKpXLFCj6Xe7lNUAzow9r3pfIacdJ7mjn0JzGwpbge"


@pytest.fixture
def auth_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Env with valid admin bcrypt hash for auth tests."""
    clear_settings_cache()
    for key, value in DEFAULT_ENV.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setenv("ADMIN__PASSWORD_HASH", ADMIN_PASSWORD_BCRYPT)
    yield
    clear_settings_cache()


def test_login_returns_jwt(auth_env: None) -> None:
    """Valid credentials return access token (JWT with sub, type, exp, iat)."""
    settings = get_settings()
    service = AuthService(settings=settings)
    token = service.login("admin", "admin")
    assert isinstance(token, str)
    payload = jwt.decode(token, settings.jwt_secret, algorithms=[JWT_ALGORITHM])
    assert payload["sub"] == "admin"
    assert payload["type"] == JWT_TYPE_ACCESS
    assert "exp" in payload
    assert "iat" in payload


def test_verify_access_token_returns_principal(auth_env: None) -> None:
    """Valid token returns AdminPrincipal."""
    settings = get_settings()
    service = AuthService(settings=settings)
    token = service.login("admin", "admin")
    principal = service.verify_access_token(token)
    assert isinstance(principal, AdminPrincipal)
    assert principal.sub == "admin"
    assert principal.type == JWT_TYPE_ACCESS


def test_expired_token_rejected(auth_env: None) -> None:
    """Expired JWT raises UnauthorizedError."""
    settings = get_settings()
    service = AuthService(settings=settings)
    now = datetime.now(timezone.utc)
    payload = {
        "sub": "admin",
        "type": JWT_TYPE_ACCESS,
        "exp": int((now - timedelta(seconds=1)).timestamp()),
        "iat": int((now - timedelta(minutes=10)).timestamp()),
    }
    token = jwt.encode(payload, settings.jwt_secret, algorithm=JWT_ALGORITHM)
    with pytest.raises(UnauthorizedError):
        service.verify_access_token(token)


def test_wrong_password_raises_unauthorized(auth_env: None) -> None:
    """Login with wrong password raises UnauthorizedError."""
    settings = get_settings()
    service = AuthService(settings=settings)
    with pytest.raises(UnauthorizedError):
        service.login("admin", "wrongpassword")


def test_wrong_username_raises_unauthorized(auth_env: None) -> None:
    """Login with wrong username raises UnauthorizedError."""
    settings = get_settings()
    service = AuthService(settings=settings)
    with pytest.raises(UnauthorizedError):
        service.login("other", "admin")
