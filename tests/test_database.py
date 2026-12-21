"""Проверки выполняются во временных каталогах pytest."""

import asyncio

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import init_database
from app.main import app
from app.repository import create_link, delete_link, get_link, list_links, record_click

URL = "https://example.org/page?a=1&b=2"


@pytest.fixture
def db(tmp_path):
    engine = init_database(tmp_path / "test.db")
    try:
        with Session(engine) as session:
            yield session
    finally:
        engine.dispose()


def test_startup_and_restart(tmp_path, monkeypatch):
    path = tmp_path / "data" / "links.db"
    monkeypatch.setenv("SHORTENER_DB_PATH", str(path))

    async def restart():
        async with app.router.lifespan_context(app):
            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                response = await client.get("/health")
                assert response.status_code == 200
                assert response.json() == {"status": "ok"}
                assert (await client.get("/")).json()["documentation"] == "/docs"
            assert path.is_file()
            assert inspect(app.state.engine).has_table("links")
            with Session(app.state.engine) as session, session.begin():
                create_link(session, URL, "demo")
        async with app.router.lifespan_context(app):
            with Session(app.state.engine) as session:
                assert get_link(session, "demo").original_url == URL

    asyncio.run(restart())


def test_defaults(db):
    link = create_link(db, URL, "abc123")
    assert link.id is not None
    assert link.clicks == 0
    assert link.created_at is not None
    assert link.last_accessed_at is None


def test_unique_code(db):
    create_link(db, URL, "same")
    db.commit()
    with pytest.raises(IntegrityError):
        create_link(db, "https://example.com/", "same")
    db.rollback()
    assert get_link(db, "same").original_url == URL


@pytest.mark.parametrize("code", ["", "x" * 33])
def test_invalid_length(db, code):
    with pytest.raises(IntegrityError):
        create_link(db, URL, code)


def test_clicks(db):
    create_link(db, URL, "go")
    assert record_click(db, "go") == URL
    assert record_click(db, "go") == URL
    db.commit()
    link = get_link(db, "go")
    assert link.clicks == 2
    assert link.last_accessed_at >= link.created_at


def test_list_and_delete(db):
    create_link(db, URL, "aa")
    create_link(db, URL, "bb")
    assert [link.short_code for link in list_links(db)] == ["bb", "aa"]
    assert delete_link(db, "aa")
    db.commit()
    assert get_link(db, "aa") is None
    assert not delete_link(db, "aa")
    assert record_click(db, "aa") is None
    assert len(list_links(db)) == 1


def test_negative_clicks(db):
    link = create_link(db, URL, "demo")
    link.clicks = -1
    with pytest.raises(IntegrityError):
        db.flush()
