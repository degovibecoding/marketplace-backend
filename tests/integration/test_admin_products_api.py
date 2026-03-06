"""Integration tests for admin products API (Step 10): auth, CRUD, image upload."""

from __future__ import annotations

from decimal import Decimal
from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event

from app.bootstrap import create_app
from app.core.config import clear_settings_cache
from app.core.db import clear_engine_cache, create_engine, create_session_factory
from app.models import Base, Product

from tests.conftest import DEFAULT_ENV

ADMIN_PASSWORD_BCRYPT = "$2b$12$pqchg5O2.ziZKpXLFCj6Xe7lNUAzow9r3pfIacdJ7mjn0JzGwpbge"


@pytest_asyncio.fixture
async def admin_app_with_db(monkeypatch: pytest.MonkeyPatch, tmp_path):
    """App with SQLite test DB, tables, and admin auth (password 'admin')."""
    clear_settings_cache()
    clear_engine_cache()
    db_path = tmp_path / "admin_products.sqlite3"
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
        p = Product(
            name="Existing Product",
            price_amount=Decimal("99.99"),
            price_currency="RUB",
            stock=10,
        )
        session.add(p)
        await session.commit()
    await engine.dispose()

    app = create_app()
    yield app
    clear_settings_cache()
    clear_engine_cache()


@pytest_asyncio.fixture
async def admin_token(admin_app_with_db):
    """Obtain admin access token for the test app."""
    async with AsyncClient(
        transport=ASGITransport(app=admin_app_with_db),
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
async def test_smoke_create_product_201(admin_app_with_db, admin_token) -> None:
    """POST /v1/admin/products with valid body returns 201 and product."""
    async with AsyncClient(
        transport=ASGITransport(app=admin_app_with_db),
        base_url="http://test",
    ) as client:
        resp = await client.post(
            "/v1/admin/products",
            headers=_headers(admin_token),
            json={
                "name": "New Product",
                "price": {"amount": 199.50, "currency": "RUB"},
                "stock": 5,
                "attributes": [{"key": "Color", "value": "Blue"}],
            },
        )
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "New Product"
    assert data["price"]["amount"] == 199.5
    assert data["stock"] == 5
    assert data["attributes"] == [{"key": "Color", "value": "Blue"}]
    assert "id" in data


@pytest.mark.asyncio
async def test_admin_products_unauthorized_without_token(admin_app_with_db) -> None:
    """Admin products endpoints return 401 without Bearer token."""
    async with AsyncClient(
        transport=ASGITransport(app=admin_app_with_db),
        base_url="http://test",
    ) as client:
        r1 = await client.get("/v1/admin/products")
        r2 = await client.post(
            "/v1/admin/products",
            json={"name": "X", "price": {"amount": 1, "currency": "RUB"}, "stock": 0},
        )
    assert r1.status_code == 401
    assert r2.status_code == 401
    assert r1.json().get("error") == "unauthorized"


@pytest.mark.asyncio
async def test_put_product_updates_only_passed_fields(admin_app_with_db, admin_token) -> None:
    """PUT /v1/admin/products/{id} with only name updates name, leaves price/stock unchanged."""
    async with AsyncClient(
        transport=ASGITransport(app=admin_app_with_db),
        base_url="http://test",
    ) as client:
        create = await client.post(
            "/v1/admin/products",
            headers=_headers(admin_token),
            json={
                "name": "Original",
                "price": {"amount": 100, "currency": "RUB"},
                "stock": 7,
            },
        )
    assert create.status_code == 201
    product_id = create.json()["id"]

    async with AsyncClient(
        transport=ASGITransport(app=admin_app_with_db),
        base_url="http://test",
    ) as client:
        update = await client.put(
            f"/v1/admin/products/{product_id}",
            headers=_headers(admin_token),
            json={"name": "Updated Name Only"},
        )
    assert update.status_code == 200
    data = update.json()
    assert data["name"] == "Updated Name Only"
    assert data["price"]["amount"] == 100
    assert data["stock"] == 7


@pytest.mark.asyncio
async def test_delete_product_204_then_not_found(admin_app_with_db, admin_token) -> None:
    """DELETE /v1/admin/products/{id} returns 204; GET then returns 404."""
    async with AsyncClient(
        transport=ASGITransport(app=admin_app_with_db),
        base_url="http://test",
    ) as client:
        create = await client.post(
            "/v1/admin/products",
            headers=_headers(admin_token),
            json={"name": "To Delete", "price": {"amount": 1, "currency": "RUB"}, "stock": 0},
        )
    assert create.status_code == 201
    product_id = create.json()["id"]

    async with AsyncClient(
        transport=ASGITransport(app=admin_app_with_db),
        base_url="http://test",
    ) as client:
        delete_resp = await client.delete(
            f"/v1/admin/products/{product_id}",
            headers=_headers(admin_token),
        )
    assert delete_resp.status_code == 204

    async with AsyncClient(
        transport=ASGITransport(app=admin_app_with_db),
        base_url="http://test",
    ) as client:
        get_resp = await client.get(
            f"/v1/admin/products/{product_id}",
            headers=_headers(admin_token),
        )
    assert get_resp.status_code == 404
    assert get_resp.json().get("error") == "not_found"


@pytest.mark.asyncio
async def test_upload_image_200_urls_and_keys_updated(admin_app_with_db, admin_token) -> None:
    """POST /v1/admin/products/{id}/image returns 200; response has image_url, thumbnail_url."""
    # Create product
    async with AsyncClient(
        transport=ASGITransport(app=admin_app_with_db),
        base_url="http://test",
    ) as client:
        create = await client.post(
            "/v1/admin/products",
            headers=_headers(admin_token),
            json={"name": "With Image", "price": {"amount": 50, "currency": "RUB"}, "stock": 1},
        )
    assert create.status_code == 201
    product_id = create.json()["id"]

    # Valid small JPEG via Pillow
    from PIL import Image
    import io
    buf = io.BytesIO()
    img = Image.new("RGB", (10, 10), color="red")
    img.save(buf, format="JPEG")
    jpeg_bytes = buf.getvalue()

    with patch(
        "app.services.admin_product_service.S3Client.upload_two_with_rollback",
        new_callable=AsyncMock,
    ):
        async with AsyncClient(
            transport=ASGITransport(app=admin_app_with_db),
            base_url="http://test",
        ) as client:
            resp = await client.post(
                f"/v1/admin/products/{product_id}/image",
                headers=_headers(admin_token),
                files={"file": ("image.jpg", jpeg_bytes, "image/jpeg")},
            )
    assert resp.status_code == 200
    data = resp.json()
    assert "image_url" in data
    assert "thumbnail_url" in data
    assert data["image_url"]
    assert data["thumbnail_url"]


@pytest.mark.asyncio
async def test_upload_image_invalid_mime_400(admin_app_with_db, admin_token) -> None:
    """POST image with unsupported content-type returns 400."""
    async with AsyncClient(
        transport=ASGITransport(app=admin_app_with_db),
        base_url="http://test",
    ) as client:
        create = await client.post(
            "/v1/admin/products",
            headers=_headers(admin_token),
            json={"name": "P", "price": {"amount": 1, "currency": "RUB"}, "stock": 0},
        )
    product_id = create.json()["id"]

    async with AsyncClient(
        transport=ASGITransport(app=admin_app_with_db),
        base_url="http://test",
    ) as client:
        resp = await client.post(
            f"/v1/admin/products/{product_id}/image",
            headers=_headers(admin_token),
            files={"file": ("file.txt", b"not an image", "text/plain")},
        )
    assert resp.status_code == 400
    assert resp.json().get("error") == "bad_request"
