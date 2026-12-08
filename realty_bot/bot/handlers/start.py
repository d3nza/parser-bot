"""/start, /help and access control."""
from __future__ import annotations

from aiogram.filters import Command, CommandStart, StateFilter

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message
from sqlalchemy import select

from realty_bot.config import settings
from realty_bot.db.models import User
from realty_bot.db.session import get_session

router = Router()


@router.message(CommandStart())
async def cmd_start(msg: Message) -> None:
    user = msg.from_user
    if user is None:
        return
    if settings.allowed_ids and user.id not in settings.allowed_ids:
        await msg.answer(
            "Извините, этот бот доступен только участникам белого списка. "
            "Попросите администратора добавить ваш Telegram id."
        )
        return

    async with get_session() as session:
        existing = await session.scalar(select(User).where(User.tg_id == user.id))
        if existing is None:
            session.add(User(tg_id=user.id, username=user.username))
            await session.commit()

    await msg.answer(
        "Привет! Я ищу квартиры в аренду на Циан, Авито, Домклик и Яндекс.Недвижимости "
        "и присылаю новые объявления, как только они появятся.\n\n"
        "Команды:\n"
        "/new_filter — создать фильтр поиска (мастер)\n"
        "/filters — список ваших фильтров\n"
        "/search — поиск без сохранения фильтра\n"
        "/help — справка"
    )


@router.message(Command("help"))
async def cmd_help(msg: Message) -> None:
    await msg.answer(
        "<b>Как пользоваться</b>\n\n"
        "1. /new_filter — создайте фильтр (город, район, цена, комнаты, тип продавца, комиссия).\n"
        "2. Бот сам будет проверять Циан / Авито / Домклик / Яндекс раз в "
        f"{settings.poll_interval_minutes} минут и присылать новые объявления.\n"
        "3. Объявления от собственников и агентств приходят раздельно.\n\n"
        "Команды:\n"
        "/new_filter, /filters, /search\n",
        parse_mode="HTML",
    )


@router.message(F.text & ~F.text.startswith("/"), StateFilter(None))
async def fallback(msg: Message) -> None:
    await msg.answer("Используйте команды: /new_filter, /filters, /search или /help")
