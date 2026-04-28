"""Bot router aggregator."""
from __future__ import annotations

from aiogram import Router

from realty_bot.bot.handlers import filters, search, start


def build_router() -> Router:
    root = Router()
    root.include_router(start.router)
    root.include_router(filters.router)
    root.include_router(search.router)
    return root
