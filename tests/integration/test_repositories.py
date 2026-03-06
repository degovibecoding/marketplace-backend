"""Integration tests for repository layer (Step 4)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
import pytest_asyncio
from sqlalchemy import event, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

import pytest

from app.core.db import create_engine, create_session_factory
from app.core.exceptions import BadRequestError
from app.models import Base, Offer, Product, ProductAttribute, Seller
from app.repositories import OfferRepository, ProductRepository, SellerRepository


@pytest_asyncio.fixture
async def session_factory(tmp_path) -> async_sessionmaker[AsyncSession]:
    database_path = tmp_path / "repos.sqlite3"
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


@pytest.mark.asyncio
async def test_list_public_products_rejects_cursor_and_offset_together(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Passing both cursor and offset raises BadRequestError."""
    repo = ProductRepository()
    async with session_factory() as session:
        with pytest.raises(BadRequestError) as exc_info:
            await repo.list_public_products(
                session, limit=10, cursor="dummy", offset=5
            )
    assert exc_info.value.status_code == 400
    assert "cursor" in exc_info.value.message.lower() or "offset" in exc_info.value.message.lower()


@pytest.mark.asyncio
async def test_cursor_pagination_no_duplicates_and_next_cursor(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Cursor pagination: correct next_cursor and no duplicates across pages."""
    async with session_factory() as session:
        for i in range(5):
            session.add(
                Product(
                    name=f"Product {i}",
                    price_amount=Decimal("99.99"),
                    price_currency="RUB",
                    stock=1,
                )
            )
        await session.commit()

    repo = ProductRepository()
    seen_ids: set = set()

    async with session_factory() as session:
        rows, next_cursor = await repo.list_public_products(session, limit=2)
    assert len(rows) == 2
    for product, _ in rows:
        seen_ids.add(product.id)
    assert next_cursor is not None

    async with session_factory() as session:
        rows2, next_cursor2 = await repo.list_public_products(
            session, limit=2, cursor=next_cursor
        )
    assert len(rows2) == 2
    for product, _ in rows2:
        assert product.id not in seen_ids
        seen_ids.add(product.id)
    assert next_cursor2 is not None

    async with session_factory() as session:
        rows3, next_cursor3 = await repo.list_public_products(
            session, limit=2, cursor=next_cursor2
        )
    assert len(rows3) == 1
    for product, _ in rows3:
        assert product.id not in seen_ids
    assert next_cursor3 is None


@pytest.mark.asyncio
async def test_public_list_nearest_delivery_date(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Public list: nearest_delivery_date is MIN(offers.delivery_date)."""
    async with session_factory() as session:
        product = Product(
            name="Headphones",
            price_amount=Decimal("1999"),
            price_currency="RUB",
            stock=10,
        )
        session.add(product)
        await session.flush()
        s1 = Seller(name="S1", rating=Decimal("4.0"))
        s2 = Seller(name="S2", rating=Decimal("4.0"))
        session.add_all([s1, s2])
        await session.flush()
        session.add_all([
            Offer(
                product_id=product.id,
                seller_id=s1.id,
                price_amount=Decimal("1899"),
                price_currency="RUB",
                delivery_date=date(2026, 3, 10),
            ),
            Offer(
                product_id=product.id,
                seller_id=s2.id,
                price_amount=Decimal("1799"),
                price_currency="RUB",
                delivery_date=date(2026, 3, 8),
            ),
        ])
        await session.commit()

    repo = ProductRepository()
    async with session_factory() as session:
        rows, _ = await repo.list_public_products(session, limit=10)
    assert len(rows) >= 1
    product_row = next((r for r in rows if r[0].id == product.id), None)
    assert product_row is not None
    _, nearest = product_row
    assert nearest == date(2026, 3, 8)


@pytest.mark.asyncio
async def test_details_offers_sorted_by_price(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Details: offers sorted by price (asc)."""
    async with session_factory() as session:
        product = Product(
            name="Phone",
            price_amount=Decimal("50000"),
            price_currency="RUB",
            stock=5,
        )
        session.add(product)
        await session.flush()
        s1 = Seller(name="S2a", rating=Decimal("4.5"))
        s2 = Seller(name="S2b", rating=Decimal("4.5"))
        session.add_all([s1, s2])
        await session.flush()
        session.add_all([
            Offer(
                product_id=product.id,
                seller_id=s1.id,
                price_amount=Decimal("52000"),
                price_currency="RUB",
                delivery_date=date(2026, 3, 9),
            ),
            Offer(
                product_id=product.id,
                seller_id=s2.id,
                price_amount=Decimal("48000"),
                price_currency="RUB",
                delivery_date=date(2026, 3, 10),
            ),
        ])
        await session.commit()

    repo = ProductRepository()
    async with session_factory() as session:
        p, attrs, offers = await repo.get_public_product_details(
            session, product.id, "price"
        )
    assert p is not None
    assert len(offers) == 2
    assert offers[0].price_amount == Decimal("48000")
    assert offers[1].price_amount == Decimal("52000")


@pytest.mark.asyncio
async def test_details_offers_sorted_by_delivery_date(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Details: offers sorted by delivery_date (asc)."""
    async with session_factory() as session:
        product = Product(
            name="Laptop",
            price_amount=Decimal("80000"),
            price_currency="RUB",
            stock=3,
        )
        session.add(product)
        await session.flush()
        s1 = Seller(name="S3a", rating=Decimal("4.8"))
        s2 = Seller(name="S3b", rating=Decimal("4.8"))
        session.add_all([s1, s2])
        await session.flush()
        session.add_all([
            Offer(
                product_id=product.id,
                seller_id=s1.id,
                price_amount=Decimal("79000"),
                price_currency="RUB",
                delivery_date=date(2026, 3, 12),
            ),
            Offer(
                product_id=product.id,
                seller_id=s2.id,
                price_amount=Decimal("81000"),
                price_currency="RUB",
                delivery_date=date(2026, 3, 7),
            ),
        ])
        await session.commit()

    repo = ProductRepository()
    async with session_factory() as session:
        p, attrs, offers = await repo.get_public_product_details(
            session, product.id, "delivery_date"
        )
    assert p is not None
    assert len(offers) == 2
    assert offers[0].delivery_date == date(2026, 3, 7)
    assert offers[1].delivery_date == date(2026, 3, 12)


@pytest.mark.asyncio
async def test_delete_product_cascades_attributes_and_offers(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Delete product removes attributes and offers (cascade)."""
    async with session_factory() as session:
        product = Product(
            name="To Delete",
            price_amount=Decimal("100"),
            price_currency="RUB",
            stock=0,
        )
        product.attributes.append(ProductAttribute(key="K", value="V"))
        session.add(product)
        await session.flush()
        seller = Seller(name="S4", rating=Decimal("3.0"))
        session.add(seller)
        await session.flush()
        offer = Offer(
            product_id=product.id,
            seller_id=seller.id,
            price_amount=Decimal("99"),
            price_currency="RUB",
            delivery_date=date(2026, 3, 8),
        )
        session.add(offer)
        await session.flush()
        product_id = product.id
        attr_ids = [a.id for a in product.attributes]
        offer_id = offer.id
        await session.commit()

    repo = ProductRepository()
    async with session_factory() as session:
        deleted = await repo.delete_product(session, product_id)
        await session.commit()
    assert deleted is True

    async with session_factory() as session:
        p = (await session.execute(select(Product).where(Product.id == product_id))).scalar_one_or_none()
        assert p is None
        for aid in attr_ids:
            a = (
                await session.execute(
                    select(ProductAttribute).where(ProductAttribute.id == aid)
                )
            ).scalar_one_or_none()
            assert a is None
        o = (await session.execute(select(Offer).where(Offer.id == offer_id))).scalar_one_or_none()
        assert o is None


@pytest.mark.asyncio
async def test_seller_repository_list_and_create(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """SellerRepository: list_sellers and create_seller."""
    repo = SellerRepository()
    async with session_factory() as session:
        sellers = await repo.list_sellers(session)
    assert sellers == []

    async with session_factory() as session:
        seller = await repo.create_seller(session, "New Seller", Decimal("4.2"))
        await session.commit()
    assert seller.id is not None
    assert seller.name == "New Seller"

    async with session_factory() as session:
        got = await repo.get_by_id(session, seller.id)
    assert got is not None
    assert got.name == "New Seller"


@pytest.mark.asyncio
async def test_offer_repository_list_create_update_delete_and_exists(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """OfferRepository: list, create, update, delete, exists_for_product."""
    async with session_factory() as session:
        product = Product(
            name="P",
            price_amount=Decimal("1"),
            price_currency="RUB",
            stock=1,
        )
        session.add(product)
        await session.flush()
        seller = Seller(name="S", rating=Decimal("5.0"))
        session.add(seller)
        await session.flush()
        await session.commit()

    repo = OfferRepository()
    async with session_factory() as session:
        offer = await repo.create_offer(
            session,
            product.id,
            seller.id,
            Decimal("0.99"),
            "RUB",
            date(2026, 3, 9),
        )
        await session.commit()
    assert offer.id is not None

    async with session_factory() as session:
        offers = await repo.list_product_offers(session, product.id)
    assert len(offers) == 1
    assert offers[0].price_amount == Decimal("0.99")

    async with session_factory() as session:
        updated = await repo.update_offer(
            session, offer.id, price_amount=Decimal("1.50")
        )
        await session.commit()
    assert updated is not None
    assert updated.price_amount == Decimal("1.50")

    async with session_factory() as session:
        exists = await repo.exists_for_product(session, offer.id, product.id)
    assert exists is True

    async with session_factory() as session:
        deleted = await repo.delete_offer(session, offer.id)
        await session.commit()
    assert deleted is True

    async with session_factory() as session:
        offers_after = await repo.list_product_offers(session, product.id)
    assert len(offers_after) == 0
