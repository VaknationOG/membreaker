"""Configuration loaded from environment / .env. Never hardcode secrets."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

from .steam_id import normalize_account_id


class ConfigError(Exception):
    pass


@dataclass
class Config:
    telegram_token: str
    account_id: int | None = None
    api_key: str | None = None
    cache_dir: Path = Path("./cache")
    data_dir: Path = Path("./data")
    main_heroes: list[str] = field(default_factory=lambda: ["Grimstroke", "Arc Warden"])


def load_config(env_file: str | None = None) -> Config:
    load_dotenv(env_file)
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        raise ConfigError("TELEGRAM_BOT_TOKEN is not set. Copy .env.example to .env and fill it in.")
    acc_raw = os.environ.get("OPENDOTA_ACCOUNT_ID", "").strip()
    account_id = normalize_account_id(acc_raw) if acc_raw else None
    mains = os.environ.get("MAIN_HEROES", "Grimstroke,Arc Warden")
    return Config(
        telegram_token=token,
        account_id=account_id,
        api_key=os.environ.get("OPENDOTA_API_KEY", "").strip() or None,
        cache_dir=Path(os.environ.get("CACHE_DIR", "./cache")),
        data_dir=Path(os.environ.get("DATA_DIR", "./data")),
        main_heroes=[m.strip() for m in mains.split(",") if m.strip()],
    )
