"""Чтение настроек бота из окружения."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Config:
    bot_token: str
    db_path: Path


def load_config() -> Config:
    load_dotenv(ROOT / ".env")
    token = os.environ.get("BOT_TOKEN", "").strip()
    if not token:
        raise SystemExit("Задай BOT_TOKEN в файле .env")
    data_dir = ROOT / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    return Config(bot_token=token, db_path=data_dir / "game.db")
