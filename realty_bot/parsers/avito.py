"""Avito parser via the public web search.

Avito's HTML carries an `__initialData__` script with structured listing data.
We do a single HTTPS GET (no headless browser) and extract that JSON. This is
fragile by nature — Avito frequently changes their bot protection; the parser
tolerates failures and just returns an empty list.
"""
from __future__ import annotations

import json
import logging
import re
import urllib.parse
from typing import Any

from bs4 import BeautifulSoup

from realty_bot.models import Listing, SellerType, Source
from realty_bot.parsers.base import BaseParser, SearchQuery

logger = logging.getLogger(__name__)

_INITIAL_RE = re.compile(r"window\.__initialData__\s*=\s*\"([^\"]+)\"")


class AvitoParser(BaseParser):
    name = "avito"

    BASE = "https://www.avito.ru"

    async def search(self, query: SearchQuery) -> list[Listing]:
        path = f"/{query.city.avito_slug}/kvartiry/sdam/na_dlitelnyy_srok-ASgBAgICAkSSA8gQ8AeQUg"
        params: dict[str, Any] = {"s": "104"}  # sort by date
        if query.price_min:
            params["pmin"] = query.price_min
        if query.price_max:
            params["pmax"] = query.price_max
        if query.rooms:
            # Avito uses params[201] for rooms; mapping: 1..5+
            for r in query.rooms:
                key = "params[201][]"
                params.setdefault(key, [])
                params[key].append(_room_avito_id(r))
        if query.seller_type == "owner":
            params["user"] = "1"
        elif query.seller_type == "agency":
            params["user"] = "2"

        url = f"{self.BASE}{path}"

        try:
            async with self._client() as c:
                r = await c.get(url, params=params)
                if r.status_code != 200:
                    logger.info("Avito: HTTP %s", r.status_code)
                    return []
                html = r.text
        except Exception as e:
            logger.warning("Avito: request failed: %s", e)
            return []

        items = _extract_initial_data(html)
        if not items:
            items = _extract_via_html(html)

        out: list[Listing] = []
        for item in items[: query.limit]:
            listing = self._to_listing(item, query)
            if listing is not None:
                out.append(listing)
        return out

    def _to_listing(self, item: dict[str, Any], query: SearchQuery) -> Listing | None:
        oid = str(item.get("id") or item.get("itemId") or "").strip()
        if not oid:
            return None
        rel = item.get("urlPath") or item.get("url") or f"/items/{oid}"
        if rel.startswith("http"):
            url = rel
        else:
            url = f"{self.BASE}{rel if rel.startswith('/') else '/' + rel}"

        price_raw = item.get("priceDetailed", {}).get("value") or item.get("price") or 0
        try:
            price = int(price_raw)
        except (TypeError, ValueError):
            return None
        if price <= 0:
            return None

        title = str(item.get("title") or "Avito")
        rooms = _rooms_from_title(title)

        seller_kind = (item.get("sellerType") or item.get("user_type") or "").lower()
        if "private" in seller_kind or "owner" in seller_kind:
            seller = SellerType.OWNER
        elif "company" in seller_kind or "agency" in seller_kind or "shop" in seller_kind:
            seller = SellerType.AGENCY
        else:
            seller = SellerType.UNKNOWN

        loc = item.get("location") or {}
        address = (
            item.get("address")
            or loc.get("name")
            or item.get("geoReferences", [{}])[0].get("content")
            or ""
        )
        district = None
        for ref in item.get("geoReferences") or []:
            if ref.get("kind") in ("district", "area"):
                district = ref.get("content")
                break

        photos: list[str] = []
        for img in item.get("images") or []:
            if isinstance(img, dict):
                u = img.get("864x648") or img.get("636x476") or img.get("default") or img.get("url")
                if u:
                    photos.append(str(u))

        return Listing(
            source=Source.AVITO,
            external_id=oid,
            url=url,
            title=title,
            price=price,
            rooms=rooms,
            area=None,
            address=str(address),
            district=district,
            city=query.city.slug,
            seller_type=seller,
            description=str(item.get("description") or ""),
            photos=photos[:5],
        )


def _room_avito_id(r: int) -> str:
    # Avito's rooms filter uses opaque ids in `params[201][]`; for studio/1-5 the
    # commonly-known ones are 5249, 5244, 5245, 5246, 5247, 5248 respectively.
    return {0: "5249", 1: "5244", 2: "5245", 3: "5246", 4: "5247", 5: "5248"}.get(r, "5244")


def _rooms_from_title(title: str) -> int | None:
    m = re.search(r"(\d+)-к", title)
    if m:
        try:
            return int(m.group(1))
        except ValueError:
            return None
    if "Студия" in title or "студи" in title.lower():
        return 0
    return None


def _extract_initial_data(html: str) -> list[dict[str, Any]]:
    m = _INITIAL_RE.search(html)
    if not m:
        return []
    raw = urllib.parse.unquote(m.group(1))
    try:
        data = json.loads(raw)
    except Exception:
        return []
    # walk down to items list
    candidate_keys = ("items", "catalog", "results")
    found: list[dict[str, Any]] = []

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            for k, v in node.items():
                if k in candidate_keys and isinstance(v, list):
                    for it in v:
                        if isinstance(it, dict) and ("id" in it or "itemId" in it):
                            found.append(it)
                walk(v)
        elif isinstance(node, list):
            for x in node:
                walk(x)

    walk(data)
    # dedup by id
    seen = set()
    out = []
    for it in found:
        oid = str(it.get("id") or it.get("itemId") or "")
        if oid and oid not in seen:
            seen.add(oid)
            out.append(it)
    return out


def _extract_via_html(html: str) -> list[dict[str, Any]]:
    """Fallback: scrape the rendered list when initial JSON is missing."""
    try:
        soup = BeautifulSoup(html, "lxml")
    except Exception:
        return []
    out: list[dict[str, Any]] = []
    for card in soup.select("div[data-marker='item']"):
        oid = card.get("data-item-id") or card.get("id")
        if not oid:
            continue
        link = card.select_one("a[itemprop='url']") or card.select_one("a[data-marker='item-title']")
        rel = link.get("href") if link else None
        title = link.get_text(strip=True) if link else ""
        price_el = card.select_one("[data-marker='item-price'] meta[itemprop='price']") or card.select_one("[data-marker='item-price']")
        price = price_el.get("content") if price_el and price_el.has_attr("content") else (price_el.get_text(strip=True) if price_el else "")
        try:
            price_int = int(re.sub(r"[^0-9]", "", str(price))) if price else 0
        except ValueError:
            price_int = 0
        out.append(
            {
                "id": str(oid),
                "title": title,
                "urlPath": rel,
                "priceDetailed": {"value": price_int},
            }
        )
    return out
