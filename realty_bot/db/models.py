"""SQLAlchemy ORM models. SQLite-only by default; works with any async SA backend."""
from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _now() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    tg_id: Mapped[int] = mapped_column(Integer, unique=True, index=True)
    username: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    filters: Mapped[list[Filter]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class Filter(Base):
    __tablename__ = "filters"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(80), default="Без названия")
    city: Mapped[str] = mapped_column(String(40), index=True)
    districts: Mapped[str | None] = mapped_column(Text)  # comma-separated names
    price_min: Mapped[int | None] = mapped_column(Integer)
    price_max: Mapped[int | None] = mapped_column(Integer)
    rooms: Mapped[str | None] = mapped_column(String(40))  # comma list e.g. "0,1,2"
    seller_type: Mapped[str] = mapped_column(String(16), default="any")  # owner / agency / any
    no_commission: Mapped[bool] = mapped_column(Boolean, default=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    user: Mapped[User] = relationship(back_populates="filters")
    notifications: Mapped[list[Notification]] = relationship(
        back_populates="filter", cascade="all, delete-orphan"
    )


class Listing(Base):
    """Cached listing snapshot. Used both for dedup and for analytics (median price)."""

    __tablename__ = "listings"
    __table_args__ = (UniqueConstraint("source", "external_id", name="uix_listing_src_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[str] = mapped_column(String(16), index=True)
    external_id: Mapped[str] = mapped_column(String(64), index=True)
    url: Mapped[str] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text, default="")
    price: Mapped[int] = mapped_column(Integer, index=True)
    rooms: Mapped[int | None] = mapped_column(Integer)
    area: Mapped[float | None] = mapped_column(Float)
    address: Mapped[str] = mapped_column(Text, default="")
    district: Mapped[str | None] = mapped_column(String(80), index=True)
    city: Mapped[str] = mapped_column(String(40), index=True)
    seller_type: Mapped[str] = mapped_column(String(16), default="unknown")
    has_commission: Mapped[bool | None] = mapped_column(Boolean)
    commission_percent: Mapped[int | None] = mapped_column(Integer)
    deposit: Mapped[int | None] = mapped_column(Integer)
    description: Mapped[str] = mapped_column(Text, default="")
    lat: Mapped[float | None] = mapped_column(Float)
    lon: Mapped[float | None] = mapped_column(Float)
    photos: Mapped[str | None] = mapped_column(Text)  # JSON list
    raw_json: Mapped[str | None] = mapped_column(Text)
    first_seen: Mapped[datetime] = mapped_column(DateTime, default=_now)
    last_seen: Mapped[datetime] = mapped_column(DateTime, default=_now, onupdate=_now)


class Notification(Base):
    """Tracks which (filter, listing) pairs we already sent so we don't double-notify."""

    __tablename__ = "notifications"
    __table_args__ = (
        UniqueConstraint("filter_id", "listing_stable_id", name="uix_notif_filter_listing"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    filter_id: Mapped[int] = mapped_column(ForeignKey("filters.id", ondelete="CASCADE"), index=True)
    listing_stable_id: Mapped[str] = mapped_column(String(96), index=True)
    sent_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    filter: Mapped[Filter] = relationship(back_populates="notifications")
