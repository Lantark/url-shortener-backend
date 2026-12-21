"""Бизнес-логика сервиса. Для одного запроса используется одна сессия."""

import secrets
import sqlite3
import string

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import repository
from app.models import Link
from app.schemas import LinkCreate

ALPHABET = string.ascii_letters + string.digits
CODE_LENGTH = 6
MAX_ATTEMPTS = 10


class CodeTakenError(Exception):
    """Пользовательский код уже занят."""


class CodeGenerationError(Exception):
    """Закончились попытки подобрать свободный код."""


class LinkNotFoundError(Exception):
    """Ссылка отсутствует или уже удалена."""


def generate_code() -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(CODE_LENGTH))


def shorten_link(db: Session, data: LinkCreate) -> Link:
    """Сохранить ссылку. Окончательную проверку уникальности выполняет SQLite."""
    for _ in range(MAX_ATTEMPTS):
        code = data.custom_code if data.custom_code is not None else generate_code()
        try:
            link = repository.create_link(db, str(data.original_url), code)
            db.commit()
            return link
        except IntegrityError as exc:
            db.rollback()
            # В таблице links единственное ограничение UNIQUE стоит на short_code.
            if getattr(exc.orig, "sqlite_errorcode", None) != sqlite3.SQLITE_CONSTRAINT_UNIQUE:
                raise
            if data.custom_code is not None:
                raise CodeTakenError("Этот короткий код уже занят") from exc
            # Совпадение случайного кода. На следующей итерации генерируем новый.
    raise CodeGenerationError("Не удалось подобрать код. Повторите запрос позже")


def get_link(db: Session, code: str) -> Link:
    """Получить статистику без увеличения счётчика."""
    link = repository.get_link(db, code)
    if link is None:
        raise LinkNotFoundError("Ссылка не найдена")
    return link


def list_links(db: Session, *, offset: int = 0, limit: int = 100) -> list[Link]:
    return repository.list_links(db, offset=offset, limit=limit)


def resolve_link(db: Session, code: str) -> str:
    """Учесть один переход и вернуть адрес для HTTP-перенаправления."""
    url = repository.record_click(db, code)
    if url is None:
        db.rollback()
        raise LinkNotFoundError("Ссылка не найдена")
    db.commit()
    return url


def delete_link(db: Session, code: str) -> None:
    if not repository.delete_link(db, code):
        db.rollback()
        raise LinkNotFoundError("Ссылка не найдена")
    db.commit()
