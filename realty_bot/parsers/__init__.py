"""Parser registry."""
from __future__ import annotations

from realty_bot.parsers.avito import AvitoParser
from realty_bot.parsers.base import BaseParser, SearchQuery
from realty_bot.parsers.cian import CianParser
from realty_bot.parsers.domclick import DomclickParser
from realty_bot.parsers.yandex import YandexParser


def all_parsers() -> list[BaseParser]:
    return [CianParser(), AvitoParser(), DomclickParser(), YandexParser()]


__all__ = ["BaseParser", "SearchQuery", "all_parsers"]
