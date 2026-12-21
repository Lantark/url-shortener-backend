"""Модель данных. Все даты в SQLite хранятся в UTC."""

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, String, Text, func, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Link(Base):
    __tablename__ = "links"
    __table_args__ = (
        CheckConstraint("clicks >= 0", name="ck_links_clicks"),
        CheckConstraint("length(short_code) BETWEEN 1 AND 32", name="ck_links_code"),
        CheckConstraint("length(trim(original_url)) > 0", name="ck_links_url"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    original_url: Mapped[str] = mapped_column(Text)
    short_code: Mapped[str] = mapped_column(String(32), unique=True)
    clicks: Mapped[int] = mapped_column(server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.current_timestamp()
    )
    last_accessed_at: Mapped[datetime | None] = mapped_column(DateTime)
