from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
import pytest_asyncio
from sqlalchemy import event, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import selectinload

from app.core.db import create_engine, create_session_factory
from app.models import Base, Offer, Product, ProductAttribute, Seller


@pytest_asyncio.fixture
async def session_factory(
    tmp_path,
) -> async_sessionmaker[AsyncSession]:
    database_path = tmp_path / "step1.sqlite3"
    engine = create_engine(f"sqlite+aiosqlite:///{database_path}")

    @event.listens_for(engine.sync_engine, "connect")
    def _enable_sqlite_foreign_keys(dbapi_connection, _) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    yield create_session_factory(engine)

    await engine.dispose()


async def test_async_session_opens(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with session_factory() as session:
        result = await session.execute(text("SELECT 1"))

    assert result.scalar_one() == 1


async def test_insert_and_read_product_seller_offer(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    product = Product(
        name="Wireless Headphones",
        price_amount=Decimal("1999.90"),
        price_currency="RUB",
        stock=15,
    )
    product.attributes.append(ProductAttribute(key="Color", value="Black"))

    seller = Seller(
        name="BestSeller LLC",
        rating=Decimal("4.7"),
    )

    offer = Offer(
        product=product,
        seller=seller,
        price_amount=Decimal("1899.90"),
        price_currency="RUB",
        delivery_date=date(2026, 3, 9),
    )

    async with session_factory() as session:
        session.add_all([product, seller, offer])
        await session.commit()

    async with session_factory() as session:
        result = await session.execute(
            select(Product)
            .options(
                selectinload(Product.attributes),
                selectinload(Product.offers).selectinload(Offer.seller),
            )
            .where(Product.id == product.id)
        )
        saved_product = result.scalar_one()

    assert saved_product.name == "Wireless Headphones"
    assert saved_product.stock == 15
    assert saved_product.attributes[0].key == "Color"
    assert saved_product.offers[0].price_amount == Decimal("1899.90")
    assert saved_product.offers[0].seller.name == "BestSeller LLC"


async def test_stock_constraint_rejects_negative_values(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with session_factory() as session:
        session.add(
            Product(
                name="Invalid Product",
                price_amount=Decimal("99.99"),
                price_currency="USD",
                stock=-1,
            )
        )

        with pytest.raises(IntegrityError):
            await session.commit()


async def test_rating_constraint_rejects_values_above_five(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with session_factory() as session:
        session.add(
            Seller(
                name="Broken Seller",
                rating=Decimal("5.1"),
            )
        )

        with pytest.raises(IntegrityError):
            await session.commit()
