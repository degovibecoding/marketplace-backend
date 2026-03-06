"""Integration tests for admin auth: login endpoint, 401 without token."""

from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from app.bootstrap import create_app
from app.core.config import clear_settings_cache

from tests.conftest import DEFAULT_ENV

# Bcrypt hash of "admin" for integration tests.
ADMIN_PASSWORD_BCRYPT = "$2b$12$pqchg5O2.ziZKpXLFCj6Xe7lNUAzow9r3pfIacdJ7mjn0JzGwpbge"


@pytest.fixture
def auth_app(monkeypatch: pytest.MonkeyPatch):
    """App with admin auth env (valid bcrypt hash)."""
    clear_settings_cache()
    for key, value in DEFAULT_ENV.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setenv("ADMIN__PASSWORD_HASH", ADMIN_PASSWORD_BCRYPT)
    app = create_app()
    yield app
    clear_settings_cache()


@pytest.mark.asyncio
async def test_login_success_returns_200_and_token(auth_app) -> None:
    """POST /v1/admin/auth/login with valid credentials returns 200 and access_token."""
    async with AsyncClient(
        transport=ASGITransport(app=auth_app),
        base_url="http://test",
    ) as client:
        resp = await client.post(
            "/v1/admin/auth/login",
            json={"username": "admin", "password": "admin"},
        )
    assert resp.status_code == 200
    data = resp.json()
    assert "access_token" in data
    assert data.get("token_type") == "bearer"


@pytest.mark.asyncio
async def test_login_wrong_password_returns_401(auth_app) -> None:
    """POST /v1/admin/auth/login with wrong password returns 401."""
    async with AsyncClient(
        transport=ASGITransport(app=auth_app),
        base_url="http://test",
    ) as client:
        resp = await client.post(
            "/v1/admin/auth/login",
            json={"username": "admin", "password": "wrong"},
        )
    assert resp.status_code == 401
    data = resp.json()
    assert data.get("error") == "unauthorized"


@pytest.mark.asyncio
async def test_protected_endpoint_without_token_returns_401(auth_app) -> None:
    """GET /v1/admin/auth/me without Bearer token returns 401."""
    async with AsyncClient(
        transport=ASGITransport(app=auth_app),
        base_url="http://test",
    ) as client:
        resp = await client.get("/v1/admin/auth/me")
    assert resp.status_code == 401
