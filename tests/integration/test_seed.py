"""Integration tests for seed script."""
from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import selectinload

from app.core.config import clear_settings_cache
from app.core.db import clear_engine_cache, create_session_factory, get_engine
from app.models import Base, Offer, Product

from tests.conftest import DEFAULT_ENV


@pytest.fixture
def seed_db_path(tmp_path: Path) -> Path:
    return tmp_path / "seed_test.db"


@pytest.fixture
def seed_env(seed_db_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    path_str = str(seed_db_path).replace("\\", "/")
    url = f"sqlite+aiosqlite:///{path_str}"
    env = {**DEFAULT_ENV, "DATABASE__URL": url}
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    clear_settings_cache()
    yield env
    clear_settings_cache()


async def _run_seed_with_mocked_s3() -> None:
    from scripts.seed import run_seed

    with (
        patch("scripts.seed.ensure_bucket_exists", new_callable=AsyncMock),
        patch("scripts.seed.upload_bytes", new_callable=AsyncMock),
    ):
        await run_seed()


def _current_week_bounds() -> tuple[date, date]:
    today = date.today()
    start = today - timedelta(days=today.weekday())
    end = start + timedelta(days=6)
    return start, end


@pytest.mark.asyncio
async def test_seed_creates_at_least_100_products(
    seed_db_path: Path,
    seed_env: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clear_engine_cache()
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    root = Path(__file__).resolve().parent.parent.parent
    monkeypatch.chdir(root)
    await _run_seed_with_mocked_s3()

    async with engine.begin() as conn:
        result = await conn.execute(text("SELECT COUNT(*) FROM products"))
        count = result.scalar_one()
    assert count >= 100


@pytest.mark.asyncio
async def test_seed_product_has_2_to_6_attributes_and_2_to_10_offers(
    seed_db_path: Path,
    seed_env: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clear_engine_cache()
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    root = Path(__file__).resolve().parent.parent.parent
    monkeypatch.chdir(root)
    await _run_seed_with_mocked_s3()

    session_factory = create_session_factory(engine)
    async with session_factory() as session:
        result = await session.execute(
            select(Product).options(
                selectinload(Product.attributes),
                selectinload(Product.offers),
            )
        )
        products = list(result.scalars().unique().all())
        for p in products:
            attr_count = len(p.attributes)
            offer_count = len(p.offers)
            assert 2 <= attr_count <= 6, f"Product {p.id} has {attr_count} attributes"
            assert 2 <= offer_count <= 10, f"Product {p.id} has {offer_count} offers"


@pytest.mark.asyncio
async def test_seed_delivery_dates_in_current_week(
    seed_db_path: Path,
    seed_env: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clear_engine_cache()
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    root = Path(__file__).resolve().parent.parent.parent
    monkeypatch.chdir(root)
    await _run_seed_with_mocked_s3()

    start_week, end_week = _current_week_bounds()
    session_factory = create_session_factory(engine)
    async with session_factory() as session:
        result = await session.execute(select(Offer))
        offers = list(result.scalars().all())
        for o in offers:
            assert start_week <= o.delivery_date <= end_week, (
                f"Offer {o.id} delivery_date {o.delivery_date} not in week {start_week}..{end_week}"
            )
