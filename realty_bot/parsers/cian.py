"""Cian parser using the `cianparser` opensource library.

Runs the (sync) library in a thread so we don't block the event loop.
"""
from __future__ import annotations

import asyncio
import logging
import re
from typing import Any

from realty_bot.models import Listing, SellerType, Source
from realty_bot.parsers.base import BaseParser, SearchQuery

logger = logging.getLogger(__name__)

_ROOM_TO_CIAN = {0: "studio", 1: 1, 2: 2, 3: 3, 4: 4, 5: 5}


class CianParser(BaseParser):
    name = "cian"

    async def search(self, query: SearchQuery) -> list[Listing]:
        return await asyncio.to_thread(self._search_sync, query)

    def _search_sync(self, query: SearchQuery) -> list[Listing]:
        try:
            import cianparser  # type: ignore[import-untyped]
        except Exception as e:  # pragma: no cover - import error
            logger.warning("cianparser unavailable: %s", e)
            return []

        try:
            parser = cianparser.CianParser(location=query.city.cian_slug)
        except Exception as e:
            logger.warning("Cian: cannot init for %s: %s", query.city.cian_slug, e)
            return []

        rooms_arg: tuple[Any, ...]
        if query.rooms:
            rooms_arg = tuple(_ROOM_TO_CIAN.get(r, r) for r in query.rooms)
        else:
            rooms_arg = ("all",)

        additional: dict[str, Any] = {"is_by_homeowner": query.seller_type == "owner"}
        if query.price_min is not None:
            additional["min_price"] = query.price_min
        if query.price_max is not None:
            additional["max_price"] = query.price_max

        try:
            raw = parser.get_flats(
                deal_type="rent_long",
                rooms=rooms_arg,
                with_saving_csv=False,
                with_extra_data=False,
                additional_settings=additional,
            )
        except Exception as e:
            logger.warning("Cian: get_flats failed: %s", e)
            return []

        out: list[Listing] = []
        for item in raw[: query.limit]:
            listing = self._to_listing(item, query)
            if listing is not None:
                out.append(listing)
        return out

    def _to_listing(self, item: dict[str, Any], query: SearchQuery) -> Listing | None:
        url = str(item.get("url") or "").strip()
        if not url:
            return None
        m = re.search(r"/(\d+)/?$", url)
        external_id = m.group(1) if m else url

        try:
            price = int(item.get("price_per_month") or item.get("price") or 0)
        except (TypeError, ValueError):
            return None
        if price <= 0:
            return None

        rooms_val = item.get("rooms_count")
        rooms: int | None
        if isinstance(rooms_val, int):
            rooms = rooms_val
        elif isinstance(rooms_val, str) and rooms_val.isdigit():
            rooms = int(rooms_val)
        else:
            rooms = 0 if "studio" in str(item.get("title", "")).lower() else None

        commissions = item.get("commissions")
        try:
            commission_percent = int(commissions) if commissions is not None else None
        except (TypeError, ValueError):
            commission_percent = None
        has_commission = (commission_percent or 0) > 0 if commission_percent is not None else None

        is_owner = bool(item.get("author_type") == "homeowner") or bool(item.get("is_by_homeowner"))
        seller = SellerType.OWNER if is_owner else SellerType.AGENCY

        district = None
        for key in ("district", "raion", "region"):
            v = item.get(key)
            if v:
                district = str(v)
                break

        photos: list[str] = []
        for k in ("photo", "photos", "image", "images"):
            v = item.get(k)
            if isinstance(v, str):
                photos.append(v)
            elif isinstance(v, list):
                photos.extend(str(x) for x in v if x)

        return Listing(
            source=Source.CIAN,
            external_id=str(external_id),
            url=url,
            title=str(item.get("title") or item.get("street") or "Cian"),
            price=price,
            rooms=rooms,
            area=_to_float(item.get("total_meters")),
            address=str(item.get("street") or item.get("address") or ""),
            district=district,
            city=query.city.slug,
            seller_type=seller,
            has_commission=has_commission,
            commission_percent=commission_percent,
            deposit=_to_int(item.get("deposit")),
            description=str(item.get("description") or ""),
            photos=photos[:5],
            raw_features={k: str(v) for k, v in item.items() if v is not None},
        )


def _to_int(v: Any) -> int | None:
    try:
        return int(v) if v is not None else None
    except (TypeError, ValueError):
        return None


def _to_float(v: Any) -> float | None:
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None
