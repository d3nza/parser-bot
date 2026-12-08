"""Filter wizard: /new_filter, /filters, delete and trigger filters."""
from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from sqlalchemy import delete, select

from realty_bot.bot.keyboards import (
    cities_kb,
    commission_kb,
    districts_kb,
    filter_actions_kb,
    rooms_kb,
    seller_kb,
)
from realty_bot.cities import get_city
from realty_bot.config import settings
from realty_bot.db.models import Filter, User
from realty_bot.db.session import get_session

router = Router()


class NewFilter(StatesGroup):
    city = State()
    districts = State()
    price = State()
    rooms = State()
    seller = State()
    commission = State()
    name = State()


def _check_access(tg_id: int) -> bool:
    return not settings.allowed_ids or tg_id in settings.allowed_ids


@router.message(Command("new_filter"))
async def start_wizard(msg: Message, state: FSMContext) -> None:
    if msg.from_user is None or not _check_access(msg.from_user.id):
        return
    await state.clear()
    await state.update_data(districts=set(), rooms=set())
    await msg.answer("Выберите город:", reply_markup=cities_kb())
    await state.set_state(NewFilter.city)


@router.callback_query(NewFilter.city, F.data.startswith("city:"))
async def chose_city(cq: CallbackQuery, state: FSMContext) -> None:
    if cq.data is None or cq.message is None:
        return
    slug = cq.data.split(":", 1)[1]
    await state.update_data(city=slug, districts=set())
    await cq.message.edit_text(
        "Выберите район(ы) или 'Любой район':",
        reply_markup=districts_kb(slug, set()),
    )
    await state.set_state(NewFilter.districts)
    await cq.answer()


@router.callback_query(NewFilter.districts, F.data.startswith("district:"))
async def toggle_district(cq: CallbackQuery, state: FSMContext) -> None:
    if cq.data is None or cq.message is None:
        return
    val = cq.data.split(":", 1)[1]
    data = await state.get_data()
    selected: set[str] = set(data.get("districts") or set())
    if val == "__any__":
        selected.clear()
        await state.update_data(districts=selected)
        await _ask_price(cq.message, state)
        await cq.answer("Без фильтра по району")
        return
    if val == "__done__":
        await _ask_price(cq.message, state)
        await cq.answer()
        return
    if val in selected:
        selected.remove(val)
    else:
        selected.add(val)
    await state.update_data(districts=selected)
    await cq.message.edit_reply_markup(
        reply_markup=districts_kb(data["city"], selected)
    )
    await cq.answer()


async def _ask_price(message: Message, state: FSMContext) -> None:
    await state.set_state(NewFilter.price)
    await message.answer(
        "Введите ценовой диапазон в рублях через дефис, например: <code>20000-45000</code>. "
        "Можно указать только верхнюю границу: <code>-50000</code>, "
        "или только нижнюю: <code>20000-</code>.",
        parse_mode="HTML",
    )


@router.message(NewFilter.price, F.text)
async def set_price(msg: Message, state: FSMContext) -> None:
    if not msg.text:
        return
    raw = msg.text.replace(" ", "").replace("_", "")
    pmin = pmax = None
    if "-" in raw:
        a, b = raw.split("-", 1)
        try:
            pmin = int(a) if a else None
            pmax = int(b) if b else None
        except ValueError:
            await msg.answer("Не понял число. Пример: 20000-45000")
            return
    elif raw.isdigit():
        pmax = int(raw)
    else:
        await msg.answer("Не понял число. Пример: 20000-45000")
        return
    await state.update_data(price_min=pmin, price_max=pmax, rooms=set())
    await msg.answer(
        "Сколько комнат? (можно несколько)",
        reply_markup=rooms_kb(set()),
    )
    await state.set_state(NewFilter.rooms)


@router.callback_query(NewFilter.rooms, F.data.startswith("rooms:"))
async def toggle_rooms(cq: CallbackQuery, state: FSMContext) -> None:
    if cq.data is None or cq.message is None:
        return
    val = cq.data.split(":", 1)[1]
    data = await state.get_data()
    selected: set[int] = set(data.get("rooms") or set())
    if val == "__any__":
        selected.clear()
        await state.update_data(rooms=selected)
        await cq.message.answer("От кого объявления?", reply_markup=seller_kb())
        await state.set_state(NewFilter.seller)
        await cq.answer("Без фильтра по комнатам")
        return
    if val == "__done__":
        await cq.message.answer("От кого объявления?", reply_markup=seller_kb())
        await state.set_state(NewFilter.seller)
        await cq.answer()
        return
    try:
        code = int(val)
    except ValueError:
        await cq.answer()
        return
    if code in selected:
        selected.remove(code)
    else:
        selected.add(code)
    await state.update_data(rooms=selected)
    await cq.message.edit_reply_markup(reply_markup=rooms_kb(selected))
    await cq.answer()


@router.callback_query(NewFilter.seller, F.data.startswith("seller:"))
async def set_seller(cq: CallbackQuery, state: FSMContext) -> None:
    if cq.data is None or cq.message is None:
        return
    seller = cq.data.split(":", 1)[1]
    await state.update_data(seller=seller)
    await cq.message.answer("Комиссия?", reply_markup=commission_kb())
    await state.set_state(NewFilter.commission)
    await cq.answer()


@router.callback_query(NewFilter.commission, F.data.startswith("commission:"))
async def set_commission(cq: CallbackQuery, state: FSMContext) -> None:
    if cq.data is None or cq.message is None or cq.from_user is None:
        return
    val = cq.data.split(":", 1)[1]
    no_comm = val == "no"
    data = await state.get_data()
    city_slug = data["city"]
    districts: set[str] = set(data.get("districts") or set())
    rooms: set[int] = set(data.get("rooms") or set())

    async with get_session() as session:
        user = await session.scalar(select(User).where(User.tg_id == cq.from_user.id))
        if user is None:
            user = User(tg_id=cq.from_user.id, username=cq.from_user.username)
            session.add(user)
            await session.flush()
        f = Filter(
            user_id=user.id,
            name=_default_name(city_slug, rooms, data.get("price_min"), data.get("price_max")),
            city=city_slug,
            districts=",".join(districts) if districts else None,
            price_min=data.get("price_min"),
            price_max=data.get("price_max"),
            rooms=",".join(str(r) for r in sorted(rooms)) if rooms else None,
            seller_type=data.get("seller", "any"),
            no_commission=no_comm,
            enabled=True,
        )
        session.add(f)
        await session.commit()
        filter_id = f.id

    await state.clear()
    await cq.message.answer(
        f"✅ Фильтр сохранён (#{filter_id}). Я начну присылать новые объявления.",
        reply_markup=filter_actions_kb(filter_id),
    )
    await cq.answer()


def _default_name(
    city: str, rooms: set[int], pmin: int | None, pmax: int | None
) -> str:
    parts: list[str] = [get_city(city).name_ru]
    if rooms:
        parts.append(", ".join(str(r) if r else "Студия" for r in sorted(rooms)))
    if pmin or pmax:
        parts.append(f"{pmin or 0}–{pmax or '∞'}")
    return " · ".join(parts)


@router.message(Command("filters"))
async def list_filters(msg: Message) -> None:
    if msg.from_user is None or not _check_access(msg.from_user.id):
        return
    async with get_session() as session:
        user = await session.scalar(select(User).where(User.tg_id == msg.from_user.id))
        if user is None:
            await msg.answer("У вас нет фильтров. Создайте /new_filter.")
            return
        rows = (
            await session.execute(select(Filter).where(Filter.user_id == user.id))
        ).scalars().all()
    if not rows:
        await msg.answer("У вас нет фильтров. Создайте /new_filter.")
        return
    for f in rows:
        await msg.answer(
            f"#{f.id} <b>{f.name}</b>\n"
            f"город: {f.city}, район: {f.districts or 'любой'}\n"
            f"цена: {f.price_min or '–'}…{f.price_max or '–'}\n"
            f"комнат: {f.rooms or 'любое'}, продавец: {f.seller_type}, "
            f"без комиссии: {'да' if f.no_commission else 'нет'}",
            parse_mode="HTML",
            reply_markup=filter_actions_kb(f.id),
        )


@router.callback_query(F.data.startswith("del:"))
async def cb_delete(cq: CallbackQuery) -> None:
    if cq.data is None or cq.message is None or cq.from_user is None:
        return
    fid = int(cq.data.split(":", 1)[1])
    async with get_session() as session:
        user = await session.scalar(select(User).where(User.tg_id == cq.from_user.id))
        if user is None:
            await cq.answer()
            return
        await session.execute(
            delete(Filter).where(Filter.id == fid, Filter.user_id == user.id)
        )
        await session.commit()
    await cq.message.edit_text("Фильтр удалён.")
    await cq.answer("Удалено")
