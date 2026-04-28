"""Market-price benchmarking based on observed listings in our DB."""
from __future__ import annotations

import statistics
from collections.abc import Iterable

from realty_bot.models import Listing


def median_price(listings: Iterable[Listing], rooms: int | None) -> int | None:
    prices = [
        x.price
        for x in listings
        if x.price > 0 and (rooms is None or x.rooms == rooms)
    ]
    if len(prices) < 3:
        return None
    return int(statistics.median(prices))


def price_verdict(listing: Listing, median: int | None) -> tuple[float | None, str]:
    """Return (delta_pct, human verdict)."""
    if median is None or median <= 0:
        return None, "недостаточно данных для сравнения"
    delta = (listing.price - median) / median * 100.0
    if delta <= -15:
        verdict = f"ниже рынка на {abs(delta):.0f}% — выгодно"
    elif delta <= -5:
        verdict = f"чуть ниже рынка ({delta:+.0f}%)"
    elif delta < 5:
        verdict = f"в рынке (~{delta:+.0f}%)"
    elif delta < 15:
        verdict = f"чуть выше рынка ({delta:+.0f}%)"
    else:
        verdict = f"завышена на {delta:.0f}% — дорого"
    return delta, verdict
