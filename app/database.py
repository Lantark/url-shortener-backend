"""Запуск SQLite и выдача отдельной сессии на запрос."""

from collections.abc import Iterator
from pathlib import Path

from fastapi import Request
from sqlalchemy import URL, Engine, create_engine
from sqlalchemy.orm import Session

from app.models import Base


def init_database(path: Path) -> Engine:
    path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(
        URL.create("sqlite", database=str(path)),
        connect_args={"check_same_thread": False, "timeout": 10},
    )
    try:
        Base.metadata.create_all(engine)
    except Exception:
        engine.dispose()
        raise
    return engine


def get_db(request: Request) -> Iterator[Session]:
    # Операции записи подтверждает вызывающий код до отправки ответа.
    with Session(request.app.state.engine, expire_on_commit=False) as session:
        yield session
