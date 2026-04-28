"""Tests for heuristic analyzers (no network, no DB)."""
from __future__ import annotations

import pytest

from realty_bot.analyzer import appliances, price, renovation
from realty_bot.models import Listing, SellerType, Source


def L(price_: int, rooms: int = 1, **kwargs) -> Listing:
    return Listing(
        source=Source.CIAN,
        external_id=str(price_),
        url="https://example.com/x",
        price=price_,
        rooms=rooms,
        seller_type=SellerType.UNKNOWN,
        city="vladivostok",
        **kwargs,
    )


def test_renovation_positive() -> None:
    score, summary = renovation.score_renovation("Сделан евроремонт, отличное состояние")
    assert score >= 4
    assert "евроремонт" in summary


def test_renovation_negative() -> None:
    score, summary = renovation.score_renovation("Без ремонта, требует ремонта")
    assert score <= 1


def test_renovation_neutral_empty() -> None:
    score, summary = renovation.score_renovation("")
    assert score == 2
    assert summary == "не указано"


def test_appliances_detection() -> None:
    text = "В квартире холодильник, плита, стиральная машина, кондиционер."
    present, missing = appliances.detect(text)
    assert "холодильник" in present
    assert "плита" in present
    assert "стиральная машина" in present
    assert "кондиционер" in present
    assert missing == []


def test_appliances_missing() -> None:
    present, missing = appliances.detect("Уютная квартира, есть мебель.")
    assert present == []
    assert "холодильник" in missing
    assert "плита" in missing


def test_median_price_basic() -> None:
    pool = [L(20000), L(30000), L(40000), L(50000), L(60000)]
    assert price.median_price(pool, rooms=1) == 40000


def test_median_price_too_few() -> None:
    pool = [L(20000), L(30000)]
    assert price.median_price(pool, rooms=1) is None


@pytest.mark.parametrize(
    "p, expected_substr",
    [
        (20000, "ниже рынка"),
        (40000, "в рынке"),
        (60000, "выше"),
    ],
)
def test_price_verdict(p: int, expected_substr: str) -> None:
    pool = [L(35000), L(40000), L(45000), L(40000), L(40000)]
    median = price.median_price(pool, rooms=1)
    assert median is not None
    delta, verdict = price.price_verdict(L(p), median)
    assert expected_substr in verdict
