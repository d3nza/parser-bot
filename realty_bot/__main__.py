"""Entry point: start the Telegram bot + APScheduler polling loop."""
from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from realty_bot.bot.handlers import build_router
from realty_bot.config import settings
from realty_bot.db.session import init_db
from realty_bot.scheduler import poll_once


def _configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )


async def _amain() -> None:
    _configure_logging()
    if not settings.bot_token:
        raise SystemExit(
            "BOT_TOKEN is empty. Set it in .env or environment before starting the bot."
        )

    await init_db()

    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(build_router())

    scheduler = AsyncIOScheduler(timezone="UTC")
    scheduler.add_job(
        poll_once,
        "interval",
        minutes=settings.poll_interval_minutes,
        kwargs={"bot": bot},
        next_run_time=None,
        max_instances=1,
        coalesce=True,
    )
    scheduler.start()
    logging.getLogger(__name__).info(
        "Bot started, polling every %s minutes", settings.poll_interval_minutes
    )

    try:
        await dp.start_polling(bot)
    finally:
        scheduler.shutdown(wait=False)
        await bot.session.close()


def main() -> None:
    asyncio.run(_amain())


if __name__ == "__main__":
    main()
