"""Smoke tests for the 3 key assignment scenarios: list products, product details, admin login."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event

from app.bootstrap import create_app
from app.core.config import clear_settings_cache
from app.core.db import clear_engine_cache, create_engine, create_session_factory
from app.models import Base, Offer, Product, Seller

from tests.conftest import DEFAULT_ENV

ADMIN_PASSWORD_BCRYPT = "$2b$12$pqchg5O2.ziZKpXLFCj6Xe7lNUAzow9r3pfIacdJ7mjn0JzGwpbge"


@pytest_asyncio.fixture
async def smoke_app(monkeypatch: pytest.MonkeyPatch, tmp_path):
    """App with SQLite and minimal data for smoke scenarios."""
    clear_settings_cache()
    clear_engine_cache()
    url = f"sqlite+aiosqlite:///{tmp_path / 'smoke.sqlite3'}"
    for key, value in DEFAULT_ENV.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setenv("DATABASE__URL", url)
    monkeypatch.setenv("ADMIN__PASSWORD_HASH", ADMIN_PASSWORD_BCRYPT)
    clear_settings_cache()

    engine = create_engine(url)
    @event.listens_for(engine.sync_engine, "connect")
    def _fk(conn, _):
        conn.cursor().execute("PRAGMA foreign_keys=ON")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = create_session_factory(engine)
    async with session_factory() as session:
        product = Product(
            name="Smoke Product",
            price_amount=Decimal("100"),
            price_currency="RUB",
            stock=3,
        )
        seller = Seller(name="Smoke Seller", rating=Decimal("4.0"))
        session.add_all([product, seller])
        await session.flush()
        session.add(
            Offer(
                product_id=product.id,
                seller_id=seller.id,
                price_amount=Decimal("99"),
                price_currency="RUB",
                delivery_date=date(2026, 3, 10),
            )
        )
        await session.commit()
    await engine.dispose()

    app = create_app()
    yield app
    clear_settings_cache()
    clear_engine_cache()


@pytest.mark.asyncio
async def test_smoke_list_products(smoke_app) -> None:
    """Key scenario 1: GET /v1/public/products returns 200 with items and next_cursor."""
    async with AsyncClient(
        transport=ASGITransport(app=smoke_app),
        base_url="http://test",
    ) as client:
        resp = await client.get("/v1/public/products", params={"limit": 20})
    assert resp.status_code == 200
    data = resp.json()
    assert "items" in data
    assert "next_cursor" in data
    assert isinstance(data["items"], list)
    assert len(data["items"]) >= 1


@pytest.mark.asyncio
async def test_smoke_product_details(smoke_app) -> None:
    """Key scenario 2: GET /v1/public/products/{id} returns 200 with attributes and offers."""
    async with AsyncClient(
        transport=ASGITransport(app=smoke_app),
        base_url="http://test",
    ) as client:
        list_resp = await client.get("/v1/public/products", params={"limit": 1})
    assert list_resp.status_code == 200
    items = list_resp.json()["items"]
    assert items
    product_id = items[0]["id"]

    async with AsyncClient(
        transport=ASGITransport(app=smoke_app),
        base_url="http://test",
    ) as client:
        resp = await client.get(f"/v1/public/products/{product_id}")
    assert resp.status_code == 200
    data = resp.json()
    assert "attributes" in data
    assert "offers" in data
    assert data["name"] == "Smoke Product"


@pytest.mark.asyncio
async def test_smoke_admin_login(smoke_app) -> None:
    """Key scenario 3: POST /v1/admin/auth/login returns 200 and access_token."""
    async with AsyncClient(
        transport=ASGITransport(app=smoke_app),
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
