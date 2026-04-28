"""Smoke test for the Telegram message formatter."""
from __future__ import annotations

from realty_bot.bot.formatters import listing_card
from realty_bot.models import Analysis, Listing, SellerType, Source


def test_listing_card_renders() -> None:
    listing = Listing(
        source=Source.CIAN,
        external_id="1",
        url="https://cian.ru/rent/flat/1",
        title="1-к, 35 м²",
        price=30000,
        rooms=1,
        area=35,
        address="ул. Светланская, 1",
        district="Ленинский",
        city="vladivostok",
        seller_type=SellerType.OWNER,
        has_commission=False,
        description="Сдаётся уютная квартира с евроремонтом, есть холодильник, плита и стиральная машина.",
    )
    analysis = Analysis(
        market_price_median=35000,
        market_price_delta_pct=-14.0,
        market_verdict="чуть ниже рынка (-14%)",
        renovation_score=4,
        renovation_summary="евроремонт",
        appliances=["холодильник", "плита", "стиральная машина"],
        missing_appliances=[],
        bus_stops_within_500m=3,
        geo_summary="автобус 120 м; остановок в 500 м: 3",
        overall_score=8,
    )
    text = listing_card(listing, analysis)
    assert "Ленинский" in text
    assert "Собственник" in text
    assert "Без комиссии" in text
    assert "евроремонт" in text
    assert "8/10" in text
    assert "<a href=" in text
