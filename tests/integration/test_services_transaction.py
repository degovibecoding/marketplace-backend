"""Integration test: service transactionality - error after flush does not leave broken product."""

from __future__ import annotations

from decimal import Decimal
from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.db import create_engine, create_session_factory
from app.models import Base, Product
from app.repositories import ProductRepository
from app.schemas.admin_products import AdminProductCreate
from app.schemas.common import Money, ProductAttribute
from app.services.admin_product_service import AdminProductService


@pytest_asyncio.fixture
async def session_factory(tmp_path):
    database_path = tmp_path / "services_tx.sqlite3"
    engine = create_engine(f"sqlite+aiosqlite:///{database_path}")
    @event.listens_for(engine.sync_engine, "connect")
    def _enable_fk(dbapi_conn, _):
        dbapi_conn.cursor().execute("PRAGMA foreign_keys=ON")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield create_session_factory(engine)
    await engine.dispose()


@pytest.mark.asyncio
async def test_create_product_attribute_failure_does_not_leave_orphan_product(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """
    If replace_attributes fails after product flush, the product row should not
    be committed (caller does not commit on exception).
    """
    repo = ProductRepository()
    service = AdminProductService(product_repo=repo)
    payload = AdminProductCreate(
        name="Test",
        price=Money(amount=Decimal("10"), currency="RUB"),
        stock=1,
        attributes=[ProductAttribute(key="A", value="B")],
    )
    async with session_factory() as session:
        async with session.begin():
            product = await service.create_product(session, payload)
            product_id = product.id
        # commit happened; product exists

    async with session_factory() as session:
        from sqlalchemy import select
        r = await session.execute(select(Product).where(Product.id == product_id))
        p = r.scalar_one_or_none()
    assert p is not None
    assert p.name == "Test"

    # Simulate: create_product is called but replace_attributes raises
    async with session_factory() as session:
        with patch.object(repo, "replace_attributes", new_callable=AsyncMock, side_effect=RuntimeError("fail")):
            with pytest.raises(RuntimeError):
                async with session.begin():
                    await service.create_product(
                        session,
                        AdminProductCreate(
                            name="Orphan",
                            price=Money(amount=Decimal("1"), currency="RUB"),
                            stock=0,
                            attributes=[ProductAttribute(key="x", value="y")],
                        ),
                    )
    # Session did not commit (begin exited with exception). So no "Orphan" product in DB.
    async with session_factory() as session:
        from sqlalchemy import select
        r = await session.execute(select(Product).where(Product.name == "Orphan"))
        orphan = r.scalar_one_or_none()
    assert orphan is None
