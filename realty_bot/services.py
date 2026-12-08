"""High-level orchestration: run all parsers in parallel, persist, dedup, analyse."""
from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Sequence

from sqlalchemy import select

from realty_bot.analyzer import analyse
from realty_bot.cities import CityConfig
from realty_bot.db.models import Filter as FilterRow
from realty_bot.db.models import Listing as ListingRow
from realty_bot.db.session import get_session
from realty_bot.models import Analysis, Listing, SellerType, Source
from realty_bot.parsers import SearchQuery, all_parsers

logger = logging.getLogger(__name__)


def filter_to_query(f: FilterRow, city: CityConfig, limit: int = 30) -> SearchQuery:
    rooms = None
    if f.rooms:
        rooms = []
        for r in f.rooms.split(","):
            r = r.strip()
            if r.isdigit():
                rooms.append(int(r))
    districts = [d.strip() for d in (f.districts or "").split(",") if d.strip()] or None
    return SearchQuery(
        city=city,
        rooms=rooms,
        price_min=f.price_min,
        price_max=f.price_max,
        districts=districts,
        seller_type=f.seller_type or "any",
        no_commission=bool(f.no_commission),
        limit=limit,
    )


def matches_filter(listing: Listing, f: FilterRow) -> bool:
    if f.price_min is not None and listing.price < f.price_min:
        return False
    if f.price_max is not None and listing.price > f.price_max:
        return False
    if f.rooms:
        wanted = {int(x) for x in f.rooms.split(",") if x.strip().isdigit()}
        if wanted and listing.rooms not in wanted:
            return False
    if f.seller_type == "owner" and listing.seller_type != SellerType.OWNER:
        return False
    if f.seller_type == "agency" and listing.seller_type != SellerType.AGENCY:
        return False
    if f.no_commission and listing.has_commission is True:
        return False
    if f.districts:
        wanted = {d.strip().lower() for d in f.districts.split(",") if d.strip()}
        if wanted and (listing.district or "").lower() not in wanted:
            # district filter is best-effort: skip if listing has no district info
            if listing.district:
                return False
    return True


async def search_all(query: SearchQuery) -> list[Listing]:
    """Run every parser concurrently and merge results, deduplicating by stable id."""
    parsers = all_parsers()
    coros = [p.search(query) for p in parsers]
    results = await asyncio.gather(*coros, return_exceptions=True)

    merged: dict[str, Listing] = {}
    for parser, res in zip(parsers, results, strict=False):
        if isinstance(res, BaseException):
            logger.warning("parser %s failed: %s", parser.name, res)
            continue
        for item in res:
            merged.setdefault(item.stable_id, item)
    return list(merged.values())


async def persist_listings(listings: Sequence[Listing]) -> list[Listing]:
    """Insert new listings, update last_seen for existing ones. Returns NEW listings only."""
    new_listings: list[Listing] = []
    async with get_session() as session:
        for item in listings:
            existing = await session.scalar(
                select(ListingRow).where(
                    ListingRow.source == item.source.value,
                    ListingRow.external_id == item.external_id,
                )
            )
            if existing is None:
                row = ListingRow(
                    source=item.source.value,
                    external_id=item.external_id,
                    url=item.url,
                    title=item.title,
                    price=item.price,
                    rooms=item.rooms,
                    area=item.area,
                    address=item.address,
                    district=item.district,
                    city=item.city,
                    seller_type=item.seller_type.value,
                    has_commission=item.has_commission,
                    commission_percent=item.commission_percent,
                    deposit=item.deposit,
                    description=item.description,
                    lat=item.lat,
                    lon=item.lon,
                    photos=json.dumps(item.photos, ensure_ascii=False) if item.photos else None,
                    raw_json=(
                        json.dumps(item.raw_features, ensure_ascii=False)
                        if item.raw_features
                        else None
                    ),
                )
                session.add(row)
                new_listings.append(item)
        await session.commit()
    return new_listings


async def get_market_pool(city: str, rooms: int | None) -> list[Listing]:
    """Recent listings for the same city/rooms — used for median price reference."""
    async with get_session() as session:
        stmt = select(ListingRow).where(ListingRow.city == city).limit(500)
        rows = (await session.execute(stmt)).scalars().all()
    pool: list[Listing] = []
    for r in rows:
        if rooms is not None and r.rooms != rooms:
            continue
        try:
            pool.append(
                Listing(
                    source=Source(r.source),
                    external_id=r.external_id,
                    url=r.url,
                    title=r.title or "",
                    price=r.price,
                    rooms=r.rooms,
                    area=r.area,
                    address=r.address or "",
                    district=r.district,
                    city=r.city,
                    seller_type=SellerType(r.seller_type),
                    has_commission=r.has_commission,
                    commission_percent=r.commission_percent,
                    deposit=r.deposit,
                    description=r.description or "",
                    lat=r.lat,
                    lon=r.lon,
                )
            )
        except Exception:
            continue
    return pool


async def analyse_listing(listing: Listing) -> Analysis:
    pool = await get_market_pool(listing.city, listing.rooms)
    return await analyse(listing, pool)
