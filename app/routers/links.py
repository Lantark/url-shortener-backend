"""Маршруты API. Операции записи подтверждает модуль services."""

from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app import services
from app.database import get_db
from app.models import Link
from app.schemas import LinkCreate, ShortCode

router = APIRouter(tags=["Links"])
Database = Annotated[Session, Depends(get_db)]


class LinkRead(BaseModel):
    id: int
    original_url: str
    short_code: str
    short_url: str = Field(description="Адрес перехода для текущего сервера.")
    clicks: int
    created_at: datetime
    last_accessed_at: datetime | None


class ErrorResponse(BaseModel):
    detail: str


not_found = {404: {"model": ErrorResponse, "description": "Ссылка не найдена"}}


def present_link(link: Link, request: Request) -> LinkRead:
    # SQLite хранит даты в UTC без обозначения часового пояса.
    last = link.last_accessed_at
    return LinkRead(
        id=link.id,
        original_url=link.original_url,
        short_code=link.short_code,
        short_url=str(request.url_for("redirect_link", code=link.short_code)),
        clicks=link.clicks,
        created_at=link.created_at.replace(tzinfo=timezone.utc),
        last_accessed_at=last.replace(tzinfo=timezone.utc) if last else None,
    )


@router.post(
    "/api/links",
    status_code=201,
    summary="Создать короткую ссылку",
    responses={
        409: {"model": ErrorResponse, "description": "Код уже занят"},
        503: {"model": ErrorResponse, "description": "Не удалось подобрать свободный код"},
    },
)
def create_link(data: LinkCreate, request: Request, db: Database) -> LinkRead:
    """Для случайного кода пропустите custom_code или передайте null."""
    return present_link(services.shorten_link(db, data), request)


@router.get("/api/links", summary="Получить список ссылок")
def list_links(
    request: Request,
    db: Database,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 100,
) -> list[LinkRead]:
    """Сначала возвращаются последние созданные ссылки."""
    links = services.list_links(db, offset=offset, limit=limit)
    return [present_link(link, request) for link in links]


@router.get("/api/links/{code}", summary="Посмотреть статистику", responses=not_found)
def read_link(code: ShortCode, request: Request, db: Database) -> LinkRead:
    """Просмотр статистики не увеличивает счётчик переходов."""
    return present_link(services.get_link(db, code), request)


@router.delete(
    "/api/links/{code}",
    status_code=204,
    response_class=Response,
    summary="Удалить ссылку",
    responses=not_found,
)
def delete_link(code: ShortCode, db: Database) -> Response:
    services.delete_link(db, code)
    return Response(status_code=204)


@router.get(
    "/r/{code}",
    name="redirect_link",
    status_code=302,
    response_class=RedirectResponse,
    summary="Перейти по короткой ссылке",
    responses={
        **not_found,
        302: {
            "description": "Переход учтён. Адрес назначения передан в Location.",
            "headers": {"Location": {"schema": {"type": "string", "format": "uri"}}},
        },
    },
)
def redirect_link(code: ShortCode, db: Database) -> RedirectResponse:
    url = services.resolve_link(db, code)
    return RedirectResponse(url, status_code=302, headers={"Cache-Control": "no-store"})
