"""Manual /search and 'run filter now' callback."""
from __future__ import annotations

import asyncio

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select

from realty_bot.bot.formatters import listing_card
from realty_bot.cities import get_city
from realty_bot.config import settings
from realty_bot.db.models import Filter, User
from realty_bot.db.session import get_session
from realty_bot.models import SellerType
from realty_bot.services import (
    analyse_listing,
    filter_to_query,
    persist_listings,
    search_all,
)

router = Router()


@router.message(Command("search"))
async def cmd_search(msg: Message) -> None:
    """Run a one-shot search using the user's most-recent filter."""
    if msg.from_user is None:
        return
    if settings.allowed_ids and msg.from_user.id not in settings.allowed_ids:
        return
    async with get_session() as session:
        user = await session.scalar(select(User).where(User.tg_id == msg.from_user.id))
        if user is None:
            await msg.answer("Сначала создайте фильтр /new_filter.")
            return
        f = await session.scalar(
            select(Filter)
            .where(Filter.user_id == user.id, Filter.enabled.is_(True))
            .order_by(Filter.id.desc())
        )
    if f is None:
        await msg.answer("Сначала создайте фильтр /new_filter.")
        return
    await _run_filter(msg, f)


@router.callback_query(F.data.startswith("run:"))
async def cb_run(cq: CallbackQuery) -> None:
    if cq.data is None or cq.message is None:
        return
    fid = int(cq.data.split(":", 1)[1])
    async with get_session() as session:
        f = await session.get(Filter, fid)
    if f is None:
        await cq.answer("Фильтр не найден")
        return
    await cq.answer("Ищу…")
    await _run_filter(cq.message, f)


async def _run_filter(target: Message, f: Filter) -> None:
    city = get_city(f.city)
    query = filter_to_query(f, city, limit=20)
    await target.answer(f"Ищу по фильтру <b>{f.name}</b>… подождите 10–30 сек.", parse_mode="HTML")

    listings = await search_all(query)
    await persist_listings(listings)

    if not listings:
        await target.answer(
            "Ничего не нашёл. Возможно, парсеры временно заблокированы — попробуйте позже."
        )
        return

    owners = [x for x in listings if x.seller_type == SellerType.OWNER]
    agencies = [x for x in listings if x.seller_type == SellerType.AGENCY]
    unknown = [x for x in listings if x.seller_type == SellerType.UNKNOWN]

    await target.answer(
        f"Найдено: <b>{len(listings)}</b>\n"
        f"🏠 Собственники: {len(owners)}\n"
        f"🏢 Агентства: {len(agencies)}\n"
        f"❔ Без указания: {len(unknown)}",
        parse_mode="HTML",
    )

    async def send_section(title: str, items: list) -> None:
        if not items:
            return
        await target.answer(f"<b>{title}</b>", parse_mode="HTML")
        items.sort(key=lambda x: x.price)
        for item in items[:10]:
            try:
                analysis = await analyse_listing(item)
                await target.answer(
                    listing_card(item, analysis),
                    parse_mode="HTML",
                    disable_web_page_preview=False,
                )
            except Exception:
                continue
            await asyncio.sleep(0.05)

    await send_section("🏠 От собственников", owners)
    await send_section("🏢 От агентств", agencies)
    if not owners and not agencies:
        await send_section("❔ Без указания типа", unknown)
