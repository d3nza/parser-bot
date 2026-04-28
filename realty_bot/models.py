"""Pydantic models shared across parsers, analyzer and bot."""
from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field


class Source(StrEnum):
    CIAN = "cian"
    AVITO = "avito"
    DOMCLICK = "domclick"
    YANDEX = "yandex"


class SellerType(StrEnum):
    OWNER = "owner"
    AGENCY = "agency"
    UNKNOWN = "unknown"


class Listing(BaseModel):
    """Normalised rental listing returned by every parser."""

    source: Source
    external_id: str = Field(description="Stable id within the source")
    url: str
    title: str = ""
    price: int = Field(ge=0, description="Monthly rent in rubles")
    rooms: int | None = Field(default=None, description="0 = studio")
    area: float | None = Field(default=None, description="Total area in m²")
    address: str = ""
    district: str | None = None
    city: str = ""
    seller_type: SellerType = SellerType.UNKNOWN
    has_commission: bool | None = None
    commission_percent: int | None = None
    deposit: int | None = None
    description: str = ""
    photos: list[str] = Field(default_factory=list)
    lat: float | None = None
    lon: float | None = None
    raw_features: dict[str, str] = Field(default_factory=dict)

    @property
    def stable_id(self) -> str:
        return f"{self.source.value}:{self.external_id}"


class Analysis(BaseModel):
    """Per-listing heuristic analysis attached to a Listing for display."""

    market_price_median: int | None = None
    market_price_delta_pct: float | None = None
    market_verdict: str = ""

    renovation_score: int = Field(default=0, ge=0, le=5)
    renovation_summary: str = ""

    appliances: list[str] = Field(default_factory=list)
    missing_appliances: list[str] = Field(default_factory=list)

    nearest_metro_m: int | None = None
    nearest_metro_name: str | None = None
    bus_stops_within_500m: int = 0
    malls_within_1km: int = 0
    schools_within_500m: int = 0
    geo_summary: str = ""

    house_summary: str = ""

    overall_score: int = Field(default=0, ge=0, le=10)
