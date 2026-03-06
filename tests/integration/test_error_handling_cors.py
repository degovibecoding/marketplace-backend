"""Integration tests for error handling, CORS, and middleware (Step 12)."""

from __future__ import annotations

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event

from app.bootstrap import create_app
from app.core.config import clear_settings_cache
from app.core.db import clear_engine_cache, create_engine, create_session_factory
from app.models import Base

from tests.conftest import DEFAULT_ENV


@pytest_asyncio.fixture
async def app_step12(monkeypatch: pytest.MonkeyPatch, tmp_path):
    """App with test env, CORS origins, and SQLite DB (empty for 404 test)."""
    clear_settings_cache()
    clear_engine_cache()
    url = f"sqlite+aiosqlite:///{tmp_path / 'step12.sqlite3'}"
    for key, value in DEFAULT_ENV.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setenv("DATABASE__URL", url)
    monkeypatch.setenv(
        "APP__CORS_ORIGINS",
        '["http://localhost:5173","http://localhost:3000"]',
    )
    clear_settings_cache()
    engine = create_engine(url)
    @event.listens_for(engine.sync_engine, "connect")
    def _fk(conn, _):
        conn.cursor().execute("PRAGMA foreign_keys=ON")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await engine.dispose()
    app = create_app()
    yield app
    clear_settings_cache()
    clear_engine_cache()


@pytest.mark.asyncio
async def test_error_response_format_404(app_step12) -> None:
    """404 response has ErrorResponse shape: error, message, optional details."""
    async with AsyncClient(
        transport=ASGITransport(app=app_step12),
        base_url="http://test",
    ) as client:
        resp = await client.get(
            "/v1/public/products/00000000-0000-0000-0000-000000000001",
        )
    assert resp.status_code == 404
    data = resp.json()
    assert "error" in data
    assert "message" in data
    assert data["error"] == "not_found"
    assert isinstance(data["message"], str)
    # details may or may not be present
    if "details" in data:
        assert isinstance(data["details"], dict)


@pytest.mark.asyncio
async def test_401_bad_token(app_step12) -> None:
    """401 with invalid Bearer token returns ErrorResponse."""
    async with AsyncClient(
        transport=ASGITransport(app=app_step12),
        base_url="http://test",
    ) as client:
        resp = await client.get(
            "/v1/admin/products",
            headers={"Authorization": "Bearer invalid-jwt-token"},
        )
    assert resp.status_code == 401
    data = resp.json()
    assert data.get("error") == "unauthorized"
    assert "message" in data


@pytest.mark.asyncio
async def test_cors_preflight_options(app_step12) -> None:
    """OPTIONS request returns CORS headers and 200."""
    async with AsyncClient(
        transport=ASGITransport(app=app_step12),
        base_url="http://test",
    ) as client:
        resp = await client.options(
            "/v1/public/products",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "GET",
            },
        )
    assert resp.status_code == 200
    # CORS middleware should set allow-origin when origin is in cors_origins
    assert resp.headers.get("access-control-allow-origin") == "http://localhost:5173"


@pytest.mark.asyncio
async def test_validation_error_serialization(app_step12) -> None:
    """RequestValidationError returns 422 with predictable error body."""
    async with AsyncClient(
        transport=ASGITransport(app=app_step12),
        base_url="http://test",
    ) as client:
        resp = await client.post(
            "/v1/admin/auth/login",
            json={"username": "admin"},  # missing required "password"
        )
    assert resp.status_code == 422
    data = resp.json()
    assert data.get("error") == "validation_error"
    assert "message" in data
    assert "details" in data
    assert "errors" in data["details"]
    assert isinstance(data["details"]["errors"], list)
