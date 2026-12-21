"""Путь к SQLite. Переменная окружения SHORTENER_DB_PATH необязательна."""

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def database_path() -> Path:
    value = os.getenv("SHORTENER_DB_PATH") or "data/links.db"
    return (PROJECT_ROOT / value).resolve()
