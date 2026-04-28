"""Common parser interface and helpers."""
from __future__ import annotations

import logging
from abc import ABC, abstractmethod

import httpx

from realty_bot.cities import CityConfig
from realty_bot.config import settings
from realty_bot.models import Listing

logger = logging.getLogger(__name__)


class ParserError(RuntimeError):
    """Raised when a parser fails irrecoverably for a particular search."""


class SearchQuery:
    """Plain DTO describing user-side filter, passed into every parser."""

    __slots__ = (
        "city",
        "rooms",
        "price_min",
        "price_max",
        "districts",
        "seller_type",
        "no_commission",
        "limit",
    )

    def __init__(
        self,
        city: CityConfig,
        rooms: list[int] | None = None,
        price_min: int | None = None,
        price_max: int | None = None,
        districts: list[str] | None = None,
        seller_type: str = "any",
        no_commission: bool = False,
        limit: int = 30,
    ) -> None:
        self.city = city
        self.rooms = rooms
        self.price_min = price_min
        self.price_max = price_max
        self.districts = districts
        self.seller_type = seller_type
        self.no_commission = no_commission
        self.limit = limit


class BaseParser(ABC):
    name: str = "base"

    def __init__(self) -> None:
        self.headers = {
            "User-Agent": settings.http_user_agent,
            "Accept-Language": "ru,en;q=0.8",
        }

    def _client(self, **kwargs: object) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            headers=self.headers,
            timeout=httpx.Timeout(20.0, connect=10.0),
            follow_redirects=True,
            **kwargs,  # type: ignore[arg-type]
        )

    @abstractmethod
    async def search(self, query: SearchQuery) -> list[Listing]:
        """Return listings matching `query` (best-effort, may be a subset)."""
