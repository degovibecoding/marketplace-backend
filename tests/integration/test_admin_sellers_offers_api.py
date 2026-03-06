"""Integration tests for admin sellers and offers API (Step 11)."""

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
async def admin_sellers_offers_app(monkeypatch: pytest.MonkeyPatch, tmp_path):
    """App with SQLite, admin auth, one product and one seller."""
    clear_settings_cache()
    clear_engine_cache()
    db_path = tmp_path / "admin_sellers_offers.sqlite3"
    url = f"sqlite+aiosqlite:///{db_path}"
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
            name="Test Product",
            price_amount=Decimal("100"),
            price_currency="RUB",
            stock=5,
        )
        seller = Seller(name="Test Seller", rating=Decimal("4.5"))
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


@pytest_asyncio.fixture
async def admin_token(admin_sellers_offers_app):
    """Admin access token."""
    async with AsyncClient(
        transport=ASGITransport(app=admin_sellers_offers_app),
        base_url="http://test",
    ) as client:
        resp = await client.post(
            "/v1/admin/auth/login",
            json={"username": "admin", "password": "admin"},
        )
    assert resp.status_code == 200
    return resp.json()["access_token"]


def _headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_get_sellers_200(admin_sellers_offers_app, admin_token) -> None:
    """GET /v1/admin/sellers with token returns 200 and list."""
    async with AsyncClient(
        transport=ASGITransport(app=admin_sellers_offers_app),
        base_url="http://test",
    ) as client:
        resp = await client.get(
            "/v1/admin/sellers",
            headers=_headers(admin_token),
        )
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) >= 1
    assert any(s["name"] == "Test Seller" for s in data)


@pytest.mark.asyncio
async def test_post_seller_201(admin_sellers_offers_app, admin_token) -> None:
    """POST /v1/admin/sellers returns 201 and seller."""
    async with AsyncClient(
        transport=ASGITransport(app=admin_sellers_offers_app),
        base_url="http://test",
    ) as client:
        resp = await client.post(
            "/v1/admin/sellers",
            headers=_headers(admin_token),
            json={"name": "New Seller", "rating": 4.0},
        )
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "New Seller"
    assert float(data["rating"]) == 4.0
    assert "id" in data


@pytest.mark.asyncio
async def test_post_offer_nonexistent_seller_404(
    admin_sellers_offers_app, admin_token
) -> None:
    """POST offer with non-existent seller_id returns 404."""
    async with AsyncClient(
        transport=ASGITransport(app=admin_sellers_offers_app),
        base_url="http://test",
    ) as client:
        # Get product id from list
        pl = await client.get("/v1/admin/products", headers=_headers(admin_token))
        assert pl.status_code == 200
        product_id = pl.json()["items"][0]["id"]
        resp = await client.post(
            f"/v1/admin/products/{product_id}/offers",
            headers=_headers(admin_token),
            json={
                "seller_id": "00000000-0000-0000-0000-000000000001",
                "price": {"amount": 50, "currency": "RUB"},
                "delivery_date": "2026-03-12",
            },
        )
    assert resp.status_code == 404
    assert resp.json().get("error") == "not_found"


@pytest.mark.asyncio
async def test_put_offer_updates_price_and_delivery_date(
    admin_sellers_offers_app, admin_token
) -> None:
    """PUT /v1/admin/offers/{id} updates price and delivery_date."""
    async with AsyncClient(
        transport=ASGITransport(app=admin_sellers_offers_app),
        base_url="http://test",
    ) as client:
        pl = await client.get("/v1/admin/products", headers=_headers(admin_token))
        product_id = pl.json()["items"][0]["id"]
        off = await client.get(
            f"/v1/admin/products/{product_id}/offers",
            headers=_headers(admin_token),
        )
        assert off.status_code == 200
        offers = off.json()
        assert offers
        offer_id = offers[0]["id"]

        resp = await client.put(
            f"/v1/admin/offers/{offer_id}",
            headers=_headers(admin_token),
            json={
                "price": {"amount": 79.99, "currency": "RUB"},
                "delivery_date": "2026-03-15",
            },
        )
    assert resp.status_code == 200
    data = resp.json()
    assert data["price"]["amount"] == 79.99
    assert data["delivery_date"] == "2026-03-15"


@pytest.mark.asyncio
async def test_delete_offer_204_then_not_found(
    admin_sellers_offers_app, admin_token
) -> None:
    """DELETE /v1/admin/offers/{id} returns 204; offer then not in list."""
    async with AsyncClient(
        transport=ASGITransport(app=admin_sellers_offers_app),
        base_url="http://test",
    ) as client:
        pl = await client.get("/v1/admin/products", headers=_headers(admin_token))
        product_id = pl.json()["items"][0]["id"]
        off = await client.get(
            f"/v1/admin/products/{product_id}/offers",
            headers=_headers(admin_token),
        )
        offer_id = off.json()[0]["id"]

        del_resp = await client.delete(
            f"/v1/admin/offers/{offer_id}",
            headers=_headers(admin_token),
        )
    assert del_resp.status_code == 204

    async with AsyncClient(
        transport=ASGITransport(app=admin_sellers_offers_app),
        base_url="http://test",
    ) as client:
        off2 = await client.get(
            f"/v1/admin/products/{product_id}/offers",
            headers=_headers(admin_token),
        )
    assert off2.status_code == 200
    ids_after = [o["id"] for o in off2.json()]
    assert offer_id not in ids_after
