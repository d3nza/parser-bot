"""Async DB session helpers."""
from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from realty_bot.config import settings
from realty_bot.db.models import Base

_engine = create_async_engine(settings.database_url, future=True, echo=False)
_session_factory: async_sessionmaker[AsyncSession] = async_sessionmaker(
    _engine, expire_on_commit=False, class_=AsyncSession
)


async def init_db() -> None:
    """Create tables and parent dir for sqlite file (idempotent)."""
    p = settings.sqlite_path
    if p is not None:
        p.parent.mkdir(parents=True, exist_ok=True)
    async with _engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


@asynccontextmanager
async def get_session() -> AsyncIterator[AsyncSession]:
    async with _session_factory() as session:
        yield session
