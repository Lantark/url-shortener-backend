"""Операции над таблицей links. Границы транзакции задаёт вызывающий код."""

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.models import Link


def create_link(db: Session, original_url: str, short_code: str) -> Link:
    link = Link(original_url=original_url, short_code=short_code)
    db.add(link)
    db.flush()
    db.refresh(link)
    return link


def get_link(db: Session, code: str) -> Link | None:
    return db.scalar(select(Link).where(Link.short_code == code))


def list_links(db: Session, *, offset: int = 0, limit: int = 100) -> list[Link]:
    query = select(Link).order_by(Link.id.desc()).offset(offset).limit(limit)
    return list(db.scalars(query))


def record_click(db: Session, code: str) -> str | None:
    # Один UPDATE считает переход и возвращает адрес в той же транзакции.
    statement = (
        update(Link)
        .where(Link.short_code == code)
        .values(clicks=Link.clicks + 1, last_accessed_at=func.current_timestamp())
        .returning(Link.original_url)
    )
    return db.scalar(statement)


def delete_link(db: Session, code: str) -> bool:
    statement = delete(Link).where(Link.short_code == code).returning(Link.id)
    return db.scalar(statement) is not None
