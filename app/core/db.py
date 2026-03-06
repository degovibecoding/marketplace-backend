from __future__ import annotations

from collections.abc import AsyncIterator
from functools import lru_cache

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings


def create_engine(database_url: str) -> AsyncEngine:
    return create_async_engine(
        database_url,
        pool_pre_ping=True,
    )


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
        class_=AsyncSession,
    )


@lru_cache(maxsize=1)
def get_engine() -> AsyncEngine:
    return create_engine(get_settings().database_url)


def clear_engine_cache() -> None:
    get_engine.cache_clear()


async def get_session() -> AsyncIterator[AsyncSession]:
    engine = get_engine()
    session_factory = create_session_factory(engine)

    async with session_factory() as session:
        yield session
