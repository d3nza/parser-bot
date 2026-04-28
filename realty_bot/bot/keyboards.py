"""Inline keyboards used by the bot (filter wizard, listing actions, etc.)."""
from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from realty_bot.cities import all_cities, get_city


def cities_kb() -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(text=c.name_ru, callback_data=f"city:{c.slug}")]
            for c in all_cities()]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def districts_kb(city_slug: str, selected: set[str]) -> InlineKeyboardMarkup:
    city = get_city(city_slug)
    rows: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []
    for d in city.districts:
        mark = "✅ " if d in selected else ""
        row.append(InlineKeyboardButton(text=f"{mark}{d}", callback_data=f"district:{d}"))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    rows.append([
        InlineKeyboardButton(text="Любой район", callback_data="district:__any__"),
        InlineKeyboardButton(text="Готово ▶", callback_data="district:__done__"),
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def rooms_kb(selected: set[int]) -> InlineKeyboardMarkup:
    options = [(0, "Студия"), (1, "1"), (2, "2"), (3, "3"), (4, "4"), (5, "5+")]
    row = []
    for code, label in options:
        mark = "✅ " if code in selected else ""
        row.append(InlineKeyboardButton(text=f"{mark}{label}", callback_data=f"rooms:{code}"))
    return InlineKeyboardMarkup(inline_keyboard=[
        row,
        [
            InlineKeyboardButton(text="Любое", callback_data="rooms:__any__"),
            InlineKeyboardButton(text="Готово ▶", callback_data="rooms:__done__"),
        ],
    ])


def seller_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="🏠 Только собственники", callback_data="seller:owner"),
        InlineKeyboardButton(text="🏢 Только агентства", callback_data="seller:agency"),
    ], [
        InlineKeyboardButton(text="Любой", callback_data="seller:any"),
    ]])


def commission_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✅ Без комиссии", callback_data="commission:no"),
        InlineKeyboardButton(text="Любая", callback_data="commission:any"),
    ]])


def filter_actions_kb(filter_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="🔎 Запустить поиск", callback_data=f"run:{filter_id}"),
        InlineKeyboardButton(text="🗑 Удалить", callback_data=f"del:{filter_id}"),
    ]])
