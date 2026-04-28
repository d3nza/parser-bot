# parser-bot

Telegram-бот для поиска квартир в аренду на агрегаторах **Циан**, **Авито**, **Домклик** и **Яндекс.Недвижимость**. По умолчанию настроен на Владивосток, расширяется добавлением одного файла.

## Что умеет

1. **Подбор объявлений по параметрам**: город, район, цена (min/max), количество комнат, тип продавца (собственник / агентство), наличие комиссии.
2. **Мониторинг новых объявлений**: фоновая задача каждые `POLL_INTERVAL_MINUTES` минут опрашивает все агрегаторы и присылает в личку каждое новое объявление, подходящее под фильтр.
3. **Анализ каждого объявления** (без платных API):
   * **Цена по рынку** — медиана по аналогичным объявлениям из накопленной базы.
   * **Качество ремонта** — балл 0–5 по ключевым словам в описании (евроремонт, дизайнерский, без ремонта и т.д.).
   * **Техника** — ищет упоминания холодильника / плиты / духовки / стиральной машины / посудомойки / СВЧ / кондиционера и помечает, что не упомянуто.
   * **Удобство передвижения** — через бесплатный OpenStreetMap Overpass API считает остановки автобуса в 500 м, ТЦ в 1 км, школы, ближайшее метро, ближайшую остановку.
   * **Дом** — этаж, материал, год постройки (если агрегатор отдаёт).
4. **Объявления от собственников и агентств показываются отдельными секциями.**

## Стек

* Python 3.11+, `aiogram` 3.x, `SQLAlchemy` (async, SQLite), `APScheduler`, `httpx`, `BeautifulSoup`.
* Парсинг: opensource-библиотека [`cianparser`](https://pypi.org/project/cianparser/) для Циана, публичные search-эндпоинты Домклика и Яндекс.Недвижимости, аккуратный HTTPS-fetch HTML/`__initialData__` для Авито.
* Никаких платных API. Анализ полностью на эвристиках + бесплатный OSM.

## Структура

```
realty_bot/
├── __main__.py            # entry point: bot + APScheduler
├── config.py              # настройки из .env через pydantic
├── models.py              # Listing, Analysis, SellerType, Source
├── services.py            # parallel-search, persist, dedup, analyse
├── cities/                # справочник городов (Vladivostok + extensible)
├── parsers/
│   ├── base.py            # BaseParser + SearchQuery
│   ├── cian.py            # via cianparser
│   ├── avito.py           # via __initialData__ + html fallback
│   ├── domclick.py        # public JSON API
│   └── yandex.py          # gate/react-page/get
├── analyzer/
│   ├── price.py           # median + verdict
│   ├── geo.py             # OSM Overpass + кэш
│   ├── renovation.py      # ключевые слова
│   └── appliances.py      # ключевые слова
├── bot/
│   ├── handlers/          # /start, /new_filter, /filters, /search
│   ├── keyboards.py       # inline keyboards
│   └── formatters.py      # листинг → красивая HTML-карточка
├── scheduler/monitor.py   # фоновый опрос всех включённых фильтров
└── db/
    ├── models.py          # SQLAlchemy ORM
    └── session.py         # async engine/session
```

## Быстрый старт

```bash
# 1. Клонировать
git clone https://github.com/d3nza/parser-bot.git
cd parser-bot

# 2. Создать виртуальное окружение и установить зависимости
python3.11 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# 3. Получить токен у @BotFather в Telegram, заполнить .env
cp .env.example .env
# Открыть .env и подставить BOT_TOKEN, ALLOWED_USER_IDS

# 4. Запустить
python -m realty_bot
```

После запуска напишите боту `/start` и затем `/new_filter`.

## Команды бота

| Команда | Что делает |
|---|---|
| `/start` | Регистрация, краткая справка |
| `/new_filter` | Пошаговый мастер: город → район → цена → комнаты → тип продавца → комиссия |
| `/filters` | Список ваших фильтров с кнопками «🔎 Запустить поиск» и «🗑 Удалить» |
| `/search` | Разовый поиск по последнему фильтру (без сохранения) |
| `/help` | Справка |

## Настройки

Через `.env` (см. `.env.example`):

| Переменная | Назначение | Пример |
|---|---|---|
| `BOT_TOKEN` | Токен от @BotFather | `123456:AAA…` |
| `ALLOWED_USER_IDS` | Белый список Telegram id через запятую | `12345,67890` |
| `DATABASE_URL` | SQLite-файл (можно поменять на postgres) | `sqlite+aiosqlite:///./data/realty.db` |
| `POLL_INTERVAL_MINUTES` | Период опроса агрегаторов | `15` |
| `DEFAULT_CITY` | slug из `realty_bot/cities` | `vladivostok` |

## Добавление нового города

В `realty_bot/cities/__init__.py` добавьте новую `CityConfig` и зарегистрируйте через `register_city(...)` (или просто добавьте в `_REGISTRY`). Нужно знать:
* `cian_slug` — slug на cian.ru (например `moskva`)
* `avito_slug` — slug на avito.ru
* `domclick_region_id` — числовой id региона (видно в URL поиска на domclick.ru)
* `yandex_rgid` — rgid (видно в URL realty.yandex.ru)
* `bbox` и `centre` — для OSM-запросов
* `districts` — список районов для inline-кнопок

## Деплой на Oracle Cloud Free Tier (бесплатно, 24/7)

1. Создайте Always-Free ARM-инстанс (4 OCPU, 24 GB RAM, Ubuntu 22.04) на https://www.oracle.com/cloud/free/.
2. Подключитесь по SSH, установите Python 3.11+:
   ```bash
   sudo apt update && sudo apt install -y python3.11 python3.11-venv git
   git clone https://github.com/d3nza/parser-bot.git && cd parser-bot
   python3.11 -m venv .venv && source .venv/bin/activate
   pip install -e .
   cp .env.example .env  # заполнить BOT_TOKEN
   ```
3. Создайте systemd-сервис `/etc/systemd/system/realty-bot.service`:
   ```ini
   [Unit]
   Description=Realty Bot
   After=network.target

   [Service]
   User=ubuntu
   WorkingDirectory=/home/ubuntu/parser-bot
   ExecStart=/home/ubuntu/parser-bot/.venv/bin/python -m realty_bot
   Restart=always
   RestartSec=5

   [Install]
   WantedBy=multi-user.target
   ```
4. `sudo systemctl daemon-reload && sudo systemctl enable --now realty-bot`. Логи: `journalctl -u realty-bot -f`.

## Тесты и линт

```bash
pytest
ruff check realty_bot tests
```

## Известные ограничения

* **Парсеры опираются на opensource-библиотеки и публичные эндпоинты.** Авито активно борется с ботами — параметры могут перестать работать в любой момент. В коде это обрабатывается мягко: упавший парсер не валит остальные.
* **Анализ ремонта/техники работает по ключевым словам** в тексте объявления, без LLM. Объявления, где описание короткое, получат нейтральный балл.
* **Гео-анализ зависит от наличия координат** в карточке объявления; если агрегатор их не отдаёт — поле пропускается.
* **Медиана цены** строится по уже виденным объявлениям, поэтому первые сутки после запуска цифры будут грубыми. Со временем точность растёт.

## Лицензия

MIT — для личного использования.
