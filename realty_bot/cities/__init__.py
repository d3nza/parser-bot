"""City registry. Adding a new city = adding a new module here and registering it."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CityConfig:
    slug: str
    name_ru: str
    # Cian region slug used by `cianparser` (e.g. 'vladivostok', 'moskva').
    cian_slug: str
    # Avito url slug, e.g. 'vladivostok'.
    avito_slug: str
    # Domclick "deal_type=rent" requires region id; numeric id from their website.
    domclick_region_id: int
    # Yandex.Realty rgid, used for /gate/react-page/get filtering.
    yandex_rgid: int
    # Bounding box (south, west, north, east) used for geo queries to OSM.
    bbox: tuple[float, float, float, float]
    # Approximate centre, used as fallback when listing has no lat/lon.
    centre: tuple[float, float]
    # Human-readable district list for the bot keyboard.
    districts: tuple[str, ...]


VLADIVOSTOK = CityConfig(
    slug="vladivostok",
    name_ru="Владивосток",
    cian_slug="vladivostok",
    avito_slug="vladivostok",
    # 4900 is the canonical Domclick region id for Приморский край;
    # listings filter by city via search query in addition.
    domclick_region_id=4900,
    # 75633 is the rgid Яндекс.Недвижимость uses for Vladivostok.
    yandex_rgid=75633,
    bbox=(43.05, 131.78, 43.25, 132.00),
    centre=(43.1155, 131.8855),
    districts=(
        "Ленинский",
        "Первомайский",
        "Первореченский",
        "Советский",
        "Фрунзенский",
        "БАМ",
        "Чуркин",
        "Эгершельд",
        "Снеговая Падь",
        "Седанка",
        "Океанская",
        "Вторая Речка",
        "Третья Рабочая",
        "Центр",
        "Тихая",
    ),
)


_REGISTRY: dict[str, CityConfig] = {
    VLADIVOSTOK.slug: VLADIVOSTOK,
}


def get_city(slug: str) -> CityConfig:
    if slug not in _REGISTRY:
        raise KeyError(f"Unknown city: {slug!r}. Known: {sorted(_REGISTRY)}")
    return _REGISTRY[slug]


def all_cities() -> list[CityConfig]:
    return list(_REGISTRY.values())


def register_city(config: CityConfig) -> None:
    _REGISTRY[config.slug] = config
