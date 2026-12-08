"""Geo analysis using OpenStreetMap Overpass API.

Free and unauthenticated. We cache results in-process to avoid hammering OSM.
"""
from __future__ import annotations

import asyncio
import logging
import math
from typing import Any

import httpx

logger = logging.getLogger(__name__)

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
_CACHE: dict[tuple[float, float, int], dict[str, Any]] = {}
_LOCK = asyncio.Lock()


def _haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> int:
    R = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    c = 2 * math.asin(math.sqrt(a))
    return int(R * c)


async def analyse_point(lat: float, lon: float, radius_m: int = 1000) -> dict[str, Any]:
    """Return counts of nearby POIs and the closest metro/bus stop, if any.

    Output keys: bus_stops_500, malls_1000, schools_500, nearest_bus_m,
    nearest_metro_m, nearest_metro_name.
    """
    key = (round(lat, 4), round(lon, 4), radius_m)
    if key in _CACHE:
        return _CACHE[key]

    query = f"""
    [out:json][timeout:15];
    (
      node["highway"="bus_stop"](around:{radius_m},{lat},{lon});
      node["public_transport"="stop_position"](around:{radius_m},{lat},{lon});
      node["railway"="subway_entrance"](around:{radius_m},{lat},{lon});
      node["station"="subway"](around:{radius_m},{lat},{lon});
      node["amenity"="school"](around:{radius_m},{lat},{lon});
      way["amenity"="school"](around:{radius_m},{lat},{lon});
      node["shop"="mall"](around:{radius_m},{lat},{lon});
      way["shop"="mall"](around:{radius_m},{lat},{lon});
      node["amenity"="marketplace"](around:{radius_m},{lat},{lon});
    );
    out center tags;
    """
    try:
        async with _LOCK, httpx.AsyncClient(timeout=20) as c:
            r = await c.post(OVERPASS_URL, data={"data": query})
            if r.status_code != 200:
                logger.info("Overpass HTTP %s", r.status_code)
                return _empty()
            data = r.json()
    except Exception as e:
        logger.warning("Overpass failed: %s", e)
        return _empty()

    bus_stops_500 = 0
    schools_500 = 0
    malls_1000 = 0
    nearest_bus = None
    nearest_metro = None
    nearest_metro_name = None

    for el in data.get("elements") or []:
        tags = el.get("tags") or {}
        elat = el.get("lat") or (el.get("center") or {}).get("lat")
        elon = el.get("lon") or (el.get("center") or {}).get("lon")
        if elat is None or elon is None:
            continue
        d = _haversine_m(lat, lon, elat, elon)

        if tags.get("highway") == "bus_stop" or tags.get("public_transport") == "stop_position":
            if d <= 500:
                bus_stops_500 += 1
            if nearest_bus is None or d < nearest_bus:
                nearest_bus = d
        if tags.get("railway") == "subway_entrance" or tags.get("station") == "subway":
            if nearest_metro is None or d < nearest_metro:
                nearest_metro = d
                nearest_metro_name = tags.get("name") or tags.get("name:ru")
        if tags.get("amenity") == "school" and d <= 500:
            schools_500 += 1
        if tags.get("shop") == "mall" or tags.get("amenity") == "marketplace":
            if d <= 1000:
                malls_1000 += 1

    result = {
        "bus_stops_500": bus_stops_500,
        "schools_500": schools_500,
        "malls_1000": malls_1000,
        "nearest_bus_m": nearest_bus,
        "nearest_metro_m": nearest_metro,
        "nearest_metro_name": nearest_metro_name,
    }
    _CACHE[key] = result
    return result


def _empty() -> dict[str, Any]:
    return {
        "bus_stops_500": 0,
        "schools_500": 0,
        "malls_1000": 0,
        "nearest_bus_m": None,
        "nearest_metro_m": None,
        "nearest_metro_name": None,
    }


def summary(geo: dict[str, Any]) -> str:
    """Return a short ru-language summary string."""
    parts: list[str] = []
    if geo.get("nearest_metro_m") is not None:
        nm = geo.get("nearest_metro_name") or "метро"
        parts.append(f"{nm} {geo['nearest_metro_m']} м")
    if geo.get("nearest_bus_m") is not None:
        parts.append(f"автобус {geo['nearest_bus_m']} м")
    if geo.get("bus_stops_500"):
        parts.append(f"остановок в 500 м: {geo['bus_stops_500']}")
    if geo.get("malls_1000"):
        parts.append(f"ТЦ в 1 км: {geo['malls_1000']}")
    if geo.get("schools_500"):
        parts.append(f"школ в 500 м: {geo['schools_500']}")
    return "; ".join(parts) if parts else "нет данных по транспорту/инфраструктуре"
