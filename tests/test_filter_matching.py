"""Tests for filter-matching logic (pure, no DB)."""
from __future__ import annotations

from types import SimpleNamespace

from realty_bot.models import Listing, SellerType, Source
from realty_bot.services import matches_filter


def L(**kw) -> Listing:
    base: dict = dict(
        source=Source.CIAN,
        external_id="1",
        url="https://x",
        price=30000,
        rooms=1,
        seller_type=SellerType.AGENCY,
        city="vladivostok",
    )
    base.update(kw)
    return Listing(**base)


def F(**kw) -> SimpleNamespace:
    base: dict = dict(
        price_min=None,
        price_max=None,
        rooms=None,
        seller_type="any",
        no_commission=False,
        districts=None,
    )
    base.update(kw)
    return SimpleNamespace(**base)


def test_price_bounds() -> None:
    assert matches_filter(L(price=25000), F(price_min=20000, price_max=30000))
    assert not matches_filter(L(price=10000), F(price_min=20000))
    assert not matches_filter(L(price=40000), F(price_max=30000))


def test_rooms_filter() -> None:
    assert matches_filter(L(rooms=2), F(rooms="1,2,3"))
    assert not matches_filter(L(rooms=4), F(rooms="1,2,3"))
    assert matches_filter(L(rooms=4), F(rooms=None))


def test_seller_filter() -> None:
    assert matches_filter(L(seller_type=SellerType.OWNER), F(seller_type="owner"))
    assert not matches_filter(L(seller_type=SellerType.AGENCY), F(seller_type="owner"))


def test_no_commission() -> None:
    assert matches_filter(L(has_commission=False), F(no_commission=True))
    assert not matches_filter(L(has_commission=True), F(no_commission=True))


def test_district_filter_skipped_when_unknown() -> None:
    assert matches_filter(L(district=None), F(districts="Ленинский"))
    assert matches_filter(L(district="Ленинский"), F(districts="Ленинский"))
    assert not matches_filter(L(district="Чуркин"), F(districts="Ленинский"))
