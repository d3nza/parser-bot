"""Format Listing + Analysis as a Telegram message (HTML)."""
from __future__ import annotations

from realty_bot.models import Analysis, Listing, SellerType


def _esc(s: str) -> str:
    return (
        (s or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


_SOURCE_LABEL = {
    "cian": "Циан",
    "avito": "Авито",
    "domclick": "Домклик",
    "yandex": "Яндекс.Недвижимость",
}


def _stars(n: int, total: int = 5) -> str:
    n = max(0, min(total, n))
    return "★" * n + "☆" * (total - n)


def listing_card(listing: Listing, analysis: Analysis) -> str:
    rooms_label = (
        "Студия" if listing.rooms == 0
        else f"{listing.rooms}-к" if listing.rooms is not None
        else "комнат не указано"
    )
    area_label = f", {listing.area:.0f} м²" if listing.area else ""
    seller_label = {
        SellerType.OWNER: "🏠 Собственник",
        SellerType.AGENCY: "🏢 Агентство",
        SellerType.UNKNOWN: "❔ Тип продавца не указан",
    }.get(listing.seller_type, "")

    if listing.has_commission is True:
        commission = (
            f"💸 Комиссия: {listing.commission_percent}%"
            if listing.commission_percent
            else "💸 Есть комиссия"
        )
    elif listing.has_commission is False:
        commission = "✅ Без комиссии"
    else:
        commission = "❔ Комиссия не указана"

    deposit = f"\nЗалог: {listing.deposit:,}".replace(",", " ") + " ₽" if listing.deposit else ""

    lines: list[str] = [
        f"<b>{_esc(rooms_label)}{_esc(area_label)} — {listing.price:,} ₽/мес</b>".replace(",", " "),
        f"<i>{_esc(_SOURCE_LABEL.get(listing.source.value, listing.source.value))}</i> · {seller_label}",
    ]
    if listing.address:
        lines.append(f"📍 {_esc(listing.address)}")
    if listing.district:
        lines.append(f"Район: {_esc(listing.district)}")
    lines.append(commission + deposit)
    lines.append("")
    lines.append("<b>Анализ</b>")

    if analysis.market_verdict:
        median = (
            f" (медиана: {analysis.market_price_median:,} ₽)".replace(",", " ")
            if analysis.market_price_median
            else ""
        )
        lines.append(f"💰 Цена: {_esc(analysis.market_verdict)}{median}")

    lines.append(f"🛠 Ремонт: {_stars(analysis.renovation_score)} — {_esc(analysis.renovation_summary)}")

    if analysis.appliances:
        lines.append("🔌 Техника: " + _esc(", ".join(analysis.appliances)))
    if analysis.missing_appliances:
        lines.append("⚠️ Не упомянуто: " + _esc(", ".join(analysis.missing_appliances)))

    if analysis.geo_summary:
        lines.append(f"🚏 {_esc(analysis.geo_summary)}")
    if analysis.house_summary:
        lines.append(f"🏗 Дом: {_esc(analysis.house_summary)}")

    lines.append("")
    lines.append(f"⭐ Общий балл: <b>{analysis.overall_score}/10</b>")
    lines.append(f'<a href="{_esc(listing.url)}">Открыть объявление →</a>')

    return "\n".join(lines)
