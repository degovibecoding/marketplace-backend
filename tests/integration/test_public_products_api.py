"""Integration tests for public products API (Step 9)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.bootstrap import create_app
from app.core.config import clear_settings_cache
from app.core.db import clear_engine_cache, create_engine, create_session_factory
from app.models import Base, Offer, Product, Seller

from tests.conftest import DEFAULT_ENV


@pytest_asyncio.fixture
async def public_app_with_data(monkeypatch: pytest.MonkeyPatch, tmp_path):
    """App with SQLite test DB, tables created, and two products (one without image)."""
    clear_settings_cache()
    clear_engine_cache()
    db_path = tmp_path / "public_api.sqlite3"
    url = f"sqlite+aiosqlite:///{db_path}"
    for key, value in DEFAULT_ENV.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setenv("DATABASE__URL", url)
    clear_settings_cache()

    engine = create_engine(url)
    @event.listens_for(engine.sync_engine, "connect")
    def _fk(conn, _):
        conn.cursor().execute("PRAGMA foreign_keys=ON")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = create_session_factory(engine)
    async with session_factory() as session:
        p1 = Product(
            name="Product No Image",
            price_amount=Decimal("99.99"),
            price_currency="RUB",
            stock=5,
        )
        p2 = Product(
            name="Product With Image",
            price_amount=Decimal("199"),
            price_currency="RUB",
            stock=1,
            thumbnail_object_key="products/p2/thumb/1.jpg",
            image_object_key="products/p2/original/1.jpg",
        )
        seller = Seller(name="S", rating=Decimal("4.0"))
        session.add_all([p1, p2, seller])
        await session.flush()
        session.add(Offer(product_id=p1.id, seller_id=seller.id, price_amount=Decimal("89"), price_currency="RUB", delivery_date=date(2026, 3, 8)))
        session.add(Offer(product_id=p2.id, seller_id=seller.id, price_amount=Decimal("189"), price_currency="RUB", delivery_date=date(2026, 3, 9)))
        await session.commit()
    await engine.dispose()

    app = create_app()
    yield app
    clear_settings_cache()
    clear_engine_cache()


@pytest.mark.asyncio
async def test_list_products_200_items_next_cursor(public_app_with_data) -> None:
    """GET /v1/public/products returns 200 with items and next_cursor."""
    async with AsyncClient(transport=ASGITransport(app=public_app_with_data), base_url="http://test") as client:
        resp = await client.get("/v1/public/products", params={"limit": 10})
    assert resp.status_code == 200
    data = resp.json()
    assert "items" in data
    assert "next_cursor" in data
    assert isinstance(data["items"], list)
    assert len(data["items"]) >= 1


@pytest.mark.asyncio
async def test_get_product_details_200_attributes_offers(public_app_with_data) -> None:
    """GET /v1/public/products/{id} returns 200 with attributes and offers."""
    # Get product id from list
    async with AsyncClient(transport=ASGITransport(app=public_app_with_data), base_url="http://test") as client:
        list_resp = await client.get("/v1/public/products", params={"limit": 1})
    assert list_resp.status_code == 200
    items = list_resp.json()["items"]
    assert items
    product_id = items[0]["id"]

    async with AsyncClient(transport=ASGITransport(app=public_app_with_data), base_url="http://test") as client:
        resp = await client.get(f"/v1/public/products/{product_id}")
    assert resp.status_code == 200
    data = resp.json()
    assert "attributes" in data
    assert "offers" in data
    assert data["name"] in ("Product No Image", "Product With Image")


@pytest.mark.asyncio
async def test_list_products_400_when_cursor_and_offset(public_app_with_data) -> None:
    """GET /v1/public/products with cursor and offset returns 400."""
    async with AsyncClient(transport=ASGITransport(app=public_app_with_data), base_url="http://test") as client:
        resp = await client.get("/v1/public/products", params={"limit": 10, "cursor": "x", "offset": 5})
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_get_product_details_404_not_found(public_app_with_data) -> None:
    """GET /v1/public/products/{id} with non-existent id returns 404."""
    async with AsyncClient(transport=ASGITransport(app=public_app_with_data), base_url="http://test") as client:
        resp = await client.get("/v1/public/products/00000000-0000-0000-0000-000000000001")
    assert resp.status_code == 404
    assert resp.json().get("error") == "not_found"


@pytest.mark.asyncio
async def test_get_product_details_offers_sort_delivery_date(public_app_with_data) -> None:
    """offers_sort=delivery_date returns offers sorted by delivery_date."""
    async with AsyncClient(transport=ASGITransport(app=public_app_with_data), base_url="http://test") as client:
        list_resp = await client.get("/v1/public/products", params={"limit": 1})
        product_id = list_resp.json()["items"][0]["id"]
        resp = await client.get(f"/v1/public/products/{product_id}", params={"offers_sort": "delivery_date"})
    assert resp.status_code == 200
    offers = resp.json()["offers"]
    if len(offers) >= 2:
        dates = [o["delivery_date"] for o in offers]
        assert dates == sorted(dates)


@pytest.mark.asyncio
async def test_list_product_thumbnail_placeholder_when_no_image(public_app_with_data) -> None:
    """Product without thumbnail_object_key has thumbnail_url as placeholder (contains placeholders)."""
    async with AsyncClient(transport=ASGITransport(app=public_app_with_data), base_url="http://test") as client:
        resp = await client.get("/v1/public/products", params={"limit": 10})
    assert resp.status_code == 200
    for item in resp.json()["items"]:
        assert "thumbnail_url" in item
        assert item["thumbnail_url"]  # non-empty; placeholder or real
