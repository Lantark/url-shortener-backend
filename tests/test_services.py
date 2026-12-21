"""Тесты бизнес-логики на отдельной SQLite для каждого сценария."""

import re
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import services
from app.database import init_database
from app.schemas import LinkCreate

URL = "https://example.org/catalog?page=2&sort=asc#items"


@pytest.fixture
def engine(tmp_path):
    instance = init_database(tmp_path / "services.db")
    try:
        yield instance
    finally:
        instance.dispose()


@pytest.fixture
def db(engine):
    with Session(engine, expire_on_commit=False) as session:
        yield session


def request_data(code=None, url=URL):
    return LinkCreate(original_url=url, custom_code=code)


@pytest.mark.parametrize("url", [
    "", "example.org", "ftp://example.org/download", "https://", "http:///path",
    "https://bad host/", "https://example.org:99999", "https://example.org/\npage",
])
def test_invalid_url(url):
    with pytest.raises(ValidationError):
        request_data(url=url)


@pytest.mark.parametrize("code", ["", "x" * 33, "a/b", "a b", "тест", "a?b", "a\n"])
def test_invalid_custom_code(code):
    with pytest.raises(ValidationError):
        request_data(code)


@pytest.mark.parametrize("code", ["a", "aZ09_-", "x" * 32])
def test_custom_code(db, code):
    link = services.shorten_link(db, request_data(code, "http://example.org/start"))
    assert link.short_code == code
    assert link.original_url == "http://example.org/start"


def test_automatic_code_and_persistence(db, engine):
    link = services.shorten_link(db, LinkCreate(original_url=URL))
    assert re.fullmatch("[A-Za-z0-9]{6}", link.short_code)
    with Session(engine) as other:
        assert services.get_link(other, link.short_code).original_url == URL


def test_code_conflict_keeps_first_link(db):
    services.shorten_link(db, request_data("same"))
    with pytest.raises(services.CodeTakenError):
        services.shorten_link(db, request_data("same", "https://example.com/other"))
    assert services.get_link(db, "same").original_url == URL
    assert services.shorten_link(db, request_data("Same")).short_code == "Same"


def test_random_collision_retries(db, monkeypatch):
    services.shorten_link(db, request_data("abc123"))
    codes = iter(["abc123", "def456"])
    monkeypatch.setattr(services, "generate_code", lambda: next(codes))
    link = services.shorten_link(db, request_data())
    assert link.short_code == "def456"
    assert len(services.list_links(db)) == 2


def test_random_attempts_limited(db, monkeypatch):
    services.shorten_link(db, request_data("abc123"))
    calls = []

    def occupied():
        calls.append(1)
        return "abc123"

    monkeypatch.setattr(services, "generate_code", occupied)
    with pytest.raises(services.CodeGenerationError):
        services.shorten_link(db, request_data())
    assert len(calls) == services.MAX_ATTEMPTS
    assert len(services.list_links(db)) == 1


def test_other_database_errors_are_not_conflicts(db, monkeypatch):
    monkeypatch.setattr(services, "generate_code", lambda: "a" * 33)
    with pytest.raises(IntegrityError):
        services.shorten_link(db, request_data())
    assert services.list_links(db) == []


def test_statistics_and_redirect(db, engine):
    saved = services.shorten_link(db, request_data("go"))
    assert services.get_link(db, "go").clicks == 0
    assert services.list_links(db)[0].clicks == 0
    assert services.resolve_link(db, "go") == URL
    assert services.resolve_link(db, "go") == URL
    assert saved.clicks == 2
    with Session(engine) as other:
        link = services.get_link(other, "go")
        assert link.clicks == 2
        assert link.last_accessed_at is not None


def test_delete_and_missing_code(db):
    services.shorten_link(db, request_data("gone"))
    services.delete_link(db, "gone")
    assert not services.list_links(db)
    for action in (services.get_link, services.resolve_link, services.delete_link):
        with pytest.raises(services.LinkNotFoundError):
            action(db, "gone")


def test_concurrent_custom_code(engine):
    start = Barrier(2, timeout=10)

    def create(url):
        with Session(engine) as session:
            start.wait()
            try:
                services.shorten_link(session, request_data("common", url))
            except services.CodeTakenError:
                return None
            return url

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(create, [URL, "https://example.com/other"]))
    assert results.count(None) == 1
    with Session(engine) as session:
        assert len(services.list_links(session)) == 1
        assert services.get_link(session, "common").original_url in results
