"""Domclick parser using their public search JSON endpoint.

Domclick exposes an unauthenticated search endpoint at
`https://api.domclick.ru/realty/search/api/v1/...` (paths shift periodically;
the implementation is intentionally tolerant — if the schema breaks the parser
returns an empty list rather than raising).
"""
from __future__ import annotations

import logging
from typing import Any

from realty_bot.models import Listing, SellerType, Source
from realty_bot.parsers.base import BaseParser, SearchQuery

logger = logging.getLogger(__name__)


class DomclickParser(BaseParser):
    name = "domclick"

    SEARCH_URL = "https://api.domclick.ru/api/aggregator/objects/v3/published/search/"

    async def search(self, query: SearchQuery) -> list[Listing]:
        params: dict[str, Any] = {
            "deal_type": "rent",
            "category": "living",
            "offer_type": "flat",
            "offset": 0,
            "limit": min(query.limit, 50),
            "sort": "-published_dt",
            "address": query.city.name_ru,
            "region_id": query.city.domclick_region_id,
        }
        if query.price_min:
            params["price__gte"] = query.price_min
        if query.price_max:
            params["price__lte"] = query.price_max
        if query.rooms:
            # Domclick uses room codes 1..5+, studio = 0
            params["rooms"] = ",".join(str(r) if r > 0 else "0" for r in query.rooms)
        if query.seller_type == "owner":
            params["seller_type"] = "owner"
        elif query.seller_type == "agency":
            params["seller_type"] = "agency"

        try:
            async with self._client() as client:
                r = await client.get(self.SEARCH_URL, params=params)
                if r.status_code != 200:
                    logger.info("Domclick: HTTP %s", r.status_code)
                    return []
                data = r.json()
        except Exception as e:
            logger.warning("Domclick: request failed: %s", e)
            return []

        items = (
            data.get("result", {}).get("items")
            or data.get("items")
            or data.get("results")
            or []
        )
        out: list[Listing] = []
        for item in items[: query.limit]:
            listing = self._to_listing(item, query)
            if listing is not None:
                out.append(listing)
        return out

    def _to_listing(self, item: dict[str, Any], query: SearchQuery) -> Listing | None:
        offer_id = str(
            item.get("id") or item.get("offer_id") or item.get("guid") or ""
        ).strip()
        if not offer_id:
            return None

        path = item.get("path") or item.get("url") or f"/card/{offer_id}/"
        if path.startswith("http"):
            url = path
        else:
            url = f"https://domclick.ru{path if path.startswith('/') else '/' + path}"

        price_raw = (
            item.get("price")
            or item.get("price_info", {}).get("price")
            or item.get("rent", {}).get("price")
            or 0
        )
        try:
            price = int(price_raw)
        except (TypeError, ValueError):
            return None
        if price <= 0:
            return None

        rooms = item.get("rooms")
        if isinstance(rooms, str) and rooms.isdigit():
            rooms = int(rooms)
        if not isinstance(rooms, int):
            rooms = None

        seller_kind = (item.get("seller", {}) or {}).get("user_type") or item.get("seller_type")
        if seller_kind in ("owner", "private", "individual"):
            seller = SellerType.OWNER
        elif seller_kind in ("agency", "agent", "company"):
            seller = SellerType.AGENCY
        else:
            seller = SellerType.UNKNOWN

        commission_percent = item.get("commission") or (
            item.get("rent", {}).get("commission") if isinstance(item.get("rent"), dict) else None
        )
        try:
            commission_percent = int(commission_percent) if commission_percent is not None else None
        except (TypeError, ValueError):
            commission_percent = None

        addr = item.get("address") or {}
        if isinstance(addr, dict):
            address_str = addr.get("display_name") or addr.get("name") or ""
            district = addr.get("district") or addr.get("neighborhood") or None
        else:
            address_str = str(addr)
            district = None

        coords = item.get("coordinates") or item.get("coord") or {}
        lat = lon = None
        if isinstance(coords, dict):
            lat = _to_float(coords.get("lat"))
            lon = _to_float(coords.get("lon") or coords.get("lng"))

        photos = []
        for ph in item.get("photos") or item.get("images") or []:
            if isinstance(ph, dict):
                u = ph.get("url") or ph.get("src")
                if u:
                    photos.append(str(u))
            elif isinstance(ph, str):
                photos.append(ph)

        return Listing(
            source=Source.DOMCLICK,
            external_id=offer_id,
            url=url,
            title=str(item.get("title") or item.get("name") or "Domclick"),
            price=price,
            rooms=rooms,
            area=_to_float((item.get("area") or {}).get("total") if isinstance(item.get("area"), dict) else item.get("total_area")),
            address=str(address_str),
            district=district,
            city=query.city.slug,
            seller_type=seller,
            has_commission=(commission_percent or 0) > 0 if commission_percent is not None else None,
            commission_percent=commission_percent,
            deposit=_to_int(item.get("deposit")),
            description=str(item.get("description") or ""),
            photos=photos[:5],
            lat=lat,
            lon=lon,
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
