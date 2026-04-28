"""Aggregate analyzer that combines price/geo/renovation/appliances modules."""
from __future__ import annotations

from collections.abc import Iterable

from realty_bot.analyzer import appliances, geo, price, renovation
from realty_bot.models import Analysis, Listing


async def analyse(
    listing: Listing,
    market_pool: Iterable[Listing],
) -> Analysis:
    text = " ".join(filter(None, [listing.title, listing.description]))

    median = price.median_price(market_pool, listing.rooms)
    delta, verdict = price.price_verdict(listing, median)

    score, ren_summary = renovation.score_renovation(text)
    present, missing = appliances.detect(text)

    geo_data: dict[str, object] = {
        "bus_stops_500": 0,
        "schools_500": 0,
        "malls_1000": 0,
        "nearest_metro_m": None,
        "nearest_metro_name": None,
    }
    if listing.lat is not None and listing.lon is not None:
        geo_data = await geo.analyse_point(listing.lat, listing.lon)

    house_summary = _house_summary(listing)
    geo_text = geo.summary(geo_data) if any(geo_data.values()) else ""

    overall = _overall_score(
        score=score,
        appliances_present=len(present),
        bus_stops=int(geo_data.get("bus_stops_500") or 0),
        delta_pct=delta,
        no_commission=(listing.has_commission is False),
    )

    return Analysis(
        market_price_median=median,
        market_price_delta_pct=delta,
        market_verdict=verdict,
        renovation_score=score,
        renovation_summary=ren_summary,
        appliances=present,
        missing_appliances=missing,
        nearest_metro_m=geo_data.get("nearest_metro_m") if isinstance(geo_data.get("nearest_metro_m"), int) else None,
        nearest_metro_name=geo_data.get("nearest_metro_name") if isinstance(geo_data.get("nearest_metro_name"), str) else None,
        bus_stops_within_500m=int(geo_data.get("bus_stops_500") or 0),
        malls_within_1km=int(geo_data.get("malls_1000") or 0),
        schools_within_500m=int(geo_data.get("schools_500") or 0),
        geo_summary=geo_text,
        house_summary=house_summary,
        overall_score=overall,
    )


def _house_summary(listing: Listing) -> str:
    feats = listing.raw_features or {}
    parts: list[str] = []
    for k_ru, k_candidates in [
        ("этаж", ("floor", "floors_count")),
        ("материал", ("house_material_type", "house_type")),
        ("год постройки", ("house_year",)),
    ]:
        for k in k_candidates:
            v = feats.get(k)
            if v:
                parts.append(f"{k_ru}: {v}")
                break
    return ", ".join(parts)


def _overall_score(
    score: int,
    appliances_present: int,
    bus_stops: int,
    delta_pct: float | None,
    no_commission: bool,
) -> int:
    s = score * 1.5  # 0..7.5
    s += min(appliances_present, 5) * 0.4  # up to 2
    s += min(bus_stops, 5) * 0.2  # up to 1
    if delta_pct is not None:
        s -= max(0.0, delta_pct) / 20.0
        s += max(0.0, -delta_pct) / 20.0
    if no_commission:
        s += 0.5
    return max(0, min(10, int(round(s))))
