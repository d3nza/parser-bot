"""Yandex.Realty parser via the public `gate/react-page/get` endpoint.

Yandex returns search results as JSON; the schema occasionally changes — this
parser is intentionally defensive and degrades gracefully when fields are
missing.
"""
from __future__ import annotations

import logging
from typing import Any

from realty_bot.models import Listing, SellerType, Source
from realty_bot.parsers.base import BaseParser, SearchQuery

logger = logging.getLogger(__name__)


class YandexParser(BaseParser):
    name = "yandex"
    URL = "https://realty.yandex.ru/gate/react-page/get/"

    async def search(self, query: SearchQuery) -> list[Listing]:
        params: dict[str, Any] = {
            "type": "RENT",
            "category": "APARTMENT",
            "rgid": query.city.yandex_rgid,
            "rentTime": "LARGE",
            "page": 0,
            "pageSize": min(query.limit, 50),
            "sort": "DATE_DESC",
        }
        if query.price_min:
            params["priceMin"] = query.price_min
        if query.price_max:
            params["priceMax"] = query.price_max
        if query.rooms:
            params["roomsTotal"] = ",".join(
                "STUDIO" if r == 0 else str(r) if r < 4 else "PLUS_4"
                for r in query.rooms
            )
        if query.seller_type == "owner":
            params["agents"] = "NO"
        elif query.seller_type == "agency":
            params["agents"] = "YES"
        if query.no_commission:
            params["agentFee"] = "NO"

        json_url = (
            "https://realty.yandex.ru/gate/react-page/get/"
            f"?rgid={query.city.yandex_rgid}&type=RENT&category=APARTMENT"
        )
        try:
            async with self._client(headers={**self.headers, "Accept": "application/json"}) as c:
                r = await c.get(json_url, params=params)
                if r.status_code != 200:
                    logger.info("Yandex: HTTP %s", r.status_code)
                    return []
                data = r.json()
        except Exception as e:
            logger.warning("Yandex: request failed: %s", e)
            return []

        offers = (
            data.get("response", {})
            .get("search", {})
            .get("offers", {})
            .get("entities", [])
        )
        out: list[Listing] = []
        for item in offers[: query.limit]:
            listing = self._to_listing(item, query)
            if listing is not None:
                out.append(listing)
        return out

    def _to_listing(self, item: dict[str, Any], query: SearchQuery) -> Listing | None:
        oid = str(item.get("offerId") or item.get("id") or "").strip()
        if not oid:
            return None
        url = f"https://realty.yandex.ru/offer/{oid}/"

        price = (item.get("price") or {}).get("value") or item.get("priceValue")
        try:
            price = int(price)
        except (TypeError, ValueError):
            return None
        if price <= 0:
            return None

        flat = item.get("flatType") or {}
        rooms_val = item.get("roomsTotal") or (flat or {}).get("rooms")
        if isinstance(rooms_val, str):
            rooms = 0 if rooms_val.upper() == "STUDIO" else int(rooms_val) if rooms_val.isdigit() else None
        elif isinstance(rooms_val, int):
            rooms = rooms_val
        else:
            rooms = None

        author = item.get("author") or {}
        cat = (author.get("category") or "").upper()
        if cat in ("OWNER", "PRIVATE_AGENT"):
            seller = SellerType.OWNER
        elif cat in ("AGENCY", "DEVELOPER", "AGENT"):
            seller = SellerType.AGENCY
        else:
            seller = SellerType.UNKNOWN

        commission_percent = item.get("agentFee")
        try:
            commission_percent = int(commission_percent) if commission_percent is not None else None
        except (TypeError, ValueError):
            commission_percent = None

        loc = item.get("location") or {}
        address = loc.get("geocoderAddress") or loc.get("address") or ""
        district = None
        for sub in loc.get("subjectFederationName"), loc.get("subLocalityName"):
            if sub:
                district = sub
                break
        lat = (loc.get("point") or {}).get("latitude")
        lon = (loc.get("point") or {}).get("longitude")

        photos = []
        for ph in item.get("photos") or []:
            if isinstance(ph, dict):
                u = ph.get("full") or ph.get("appLarge") or ph.get("appMiddle") or ph.get("url")
                if u:
                    photos.append(str(u))

        area = ((item.get("area") or {}).get("value")) if isinstance(item.get("area"), dict) else None

        return Listing(
            source=Source.YANDEX,
            external_id=oid,
            url=url,
            title=str(item.get("title") or "Yandex"),
            price=price,
            rooms=rooms,
            area=_to_float(area),
            address=str(address),
            district=district,
            city=query.city.slug,
            seller_type=seller,
            has_commission=(commission_percent or 0) > 0 if commission_percent is not None else None,
            commission_percent=commission_percent,
            deposit=_to_int((item.get("deposit") or {}).get("value") if isinstance(item.get("deposit"), dict) else item.get("deposit")),
            description=str(item.get("description") or ""),
            photos=photos[:5],
            lat=_to_float(lat),
            lon=_to_float(lon),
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
