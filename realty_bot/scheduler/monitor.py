"""Background polling loop: for each enabled filter, fetch listings, dedup, notify."""
from __future__ import annotations

import logging

from aiogram import Bot
from sqlalchemy import select

from realty_bot.bot.formatters import listing_card
from realty_bot.cities import get_city
from realty_bot.db.models import Filter, Notification, User
from realty_bot.db.session import get_session
from realty_bot.services import (
    analyse_listing,
    filter_to_query,
    matches_filter,
    persist_listings,
    search_all,
)

logger = logging.getLogger(__name__)


async def poll_once(bot: Bot) -> None:
    """One pass over all enabled filters."""
    async with get_session() as session:
        rows = (
            await session.execute(
                select(Filter, User)
                .join(User, User.id == Filter.user_id)
                .where(Filter.enabled.is_(True))
            )
        ).all()

    if not rows:
        logger.debug("No enabled filters to poll")
        return

    for f, user in rows:
        try:
            await _process_filter(bot, f, user.tg_id)
        except Exception:
            logger.exception("Filter %s failed", f.id)


async def _process_filter(bot: Bot, f: Filter, tg_id: int) -> None:
    try:
        city = get_city(f.city)
    except KeyError:
        logger.warning("Filter %s references unknown city %s", f.id, f.city)
        return

    query = filter_to_query(f, city, limit=30)
    listings = await search_all(query)
    new_listings = await persist_listings(listings)
    if not new_listings:
        return

    new_listings = [x for x in new_listings if matches_filter(x, f)]
    if not new_listings:
        return

    async with get_session() as session:
        for item in new_listings:
            existing = await session.scalar(
                select(Notification).where(
                    Notification.filter_id == f.id,
                    Notification.listing_stable_id == item.stable_id,
                )
            )
            if existing is not None:
                continue
            try:
                analysis = await analyse_listing(item)
                await bot.send_message(
                    tg_id,
                    text=f"🆕 Новое по фильтру #{f.id} «{f.name}»\n\n"
                    + listing_card(item, analysis),
                    parse_mode="HTML",
                    disable_web_page_preview=False,
                )
                session.add(
                    Notification(
                        filter_id=f.id,
                        listing_stable_id=item.stable_id,
                    )
                )
                await session.commit()
            except Exception:
                logger.exception(
                    "Failed to send notification for filter=%s id=%s", f.id, item.stable_id
                )
                await session.rollback()
