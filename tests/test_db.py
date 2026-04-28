"""Tests for DB models / session creation against in-memory SQLite."""
from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from realty_bot.db.models import Base, Filter, User


@pytest.fixture
async def session_factory():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield async_sessionmaker(engine, expire_on_commit=False)
    await engine.dispose()


async def test_create_user_and_filter(session_factory) -> None:
    async with session_factory() as s:
        u = User(tg_id=42, username="test")
        s.add(u)
        await s.flush()
        f = Filter(
            user_id=u.id,
            name="Vlad 1k",
            city="vladivostok",
            price_min=20000,
            price_max=40000,
            rooms="1",
            seller_type="any",
            no_commission=False,
        )
        s.add(f)
        await s.commit()

        users = (await s.execute(select(User))).scalars().all()
        assert len(users) == 1
        filters = (await s.execute(select(Filter))).scalars().all()
        assert len(filters) == 1
        assert filters[0].city == "vladivostok"
