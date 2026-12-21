"""Проверка запроса на создание ссылки до обращения к SQLite."""

import re
from typing import Annotated

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field, field_validator


ShortCode = Annotated[
    str, Field(min_length=1, max_length=32, pattern=r"^[A-Za-z0-9_-]+$")
]


class LinkCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    original_url: AnyHttpUrl = Field(
        description="Полный адрес назначения с протоколом HTTP или HTTPS.",
        examples=["https://example.org/catalog?page=2#items"],
    )
    custom_code: ShortCode | None = Field(
        default=None,
        description="Необязательный код. Без него сервер сгенерирует код автоматически.",
        examples=["my-link"],
    )

    @field_validator("original_url", mode="before")
    @classmethod
    def check_url_format(cls, value: object) -> str:
        # URL-парсер может исправить пропущенные слеши. Требуем явный протокол и хост.
        if not isinstance(value, str) or not re.match(
            r"^https?://[^/?#\\\s]", value, re.IGNORECASE
        ):
            raise ValueError("Укажите адрес вида https://example.org/page")
        if re.search(r"[\s\\\x00-\x1f\x7f]", value):
            raise ValueError("Проверьте пробелы, обратные слеши и управляющие символы")
        return value
