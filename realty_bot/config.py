"""Application configuration loaded from environment / .env."""
from __future__ import annotations

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    bot_token: str = Field(default="", description="Telegram bot token from @BotFather")
    allowed_user_ids: str = Field(default="", description="Comma-separated allowlist of TG user ids")
    database_url: str = Field(default="sqlite+aiosqlite:///./data/realty.db")
    poll_interval_minutes: int = Field(default=15, ge=1, le=1440)
    price_history_limit: int = Field(default=500, ge=10)
    http_user_agent: str = Field(
        default=(
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
        )
    )
    default_city: str = Field(default="vladivostok")

    @property
    def allowed_ids(self) -> set[int]:
        if not self.allowed_user_ids.strip():
            return set()
        out: set[int] = set()
        for part in self.allowed_user_ids.split(","):
            part = part.strip()
            if part:
                try:
                    out.add(int(part))
                except ValueError:
                    continue
        return out

    @property
    def sqlite_path(self) -> Path | None:
        # extract local file path for sqlite urls so we can mkdir its parent
        url = self.database_url
        prefix = "sqlite+aiosqlite:///"
        if url.startswith(prefix):
            return Path(url[len(prefix):])
        if url.startswith("sqlite:///"):
            return Path(url[len("sqlite:///"):])
        return None


settings = Settings()
