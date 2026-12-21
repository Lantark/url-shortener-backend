"""Проверка HTTP API с изолированным файлом SQLite для каждого теста."""

import re

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.exc import OperationalError

from app import services
from app.database import init_database
from app.main import app

URL = "https://example.org/catalog?page=2&sort=asc#items"
DATA = {"original_url": URL, "custom_code": "my-link"}
ORIGIN = "https://lantark.github.io"
pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def client(tmp_path, monkeypatch):
    monkeypatch.setenv("SHORTENER_DB_PATH", str(tmp_path / "api.db"))
    async with app.router.lifespan_context(app):
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://localhost:8123",
            follow_redirects=False,
        ) as http:
            yield http


async def test_full_lifecycle(client):
    assert (await client.get("/api/links")).json() == []
    created = await client.post("/api/links", json=DATA)
    assert created.status_code == 201
    link = created.json()
    assert link["short_url"] == "http://localhost:8123/r/my-link"
    assert link["original_url"] == URL
    assert link["clicks"] == 0
    assert link["created_at"].endswith("Z")
    assert link["last_accessed_at"] is None
    path = "/api/links/my-link"
    assert (await client.get(path)).json() == link
    assert (await client.get("/api/links")).json() == [link]
    for count in (1, 2):
        redirect = await client.get(link["short_url"])
        assert redirect.status_code == 302
        assert redirect.headers["location"] == URL
        assert redirect.headers["cache-control"] == "no-store"
        stats = (await client.get(path)).json()
        assert stats["clicks"] == count
        assert stats["last_accessed_at"].endswith("Z")
    deleted = await client.delete(path)
    assert deleted.status_code == 204
    assert deleted.content == b""
    assert (await client.get("/api/links")).json() == []
    assert (await client.get(link["short_url"])).status_code == 404


async def test_automatic_code_and_dynamic_host(client):
    response = await client.post("/api/links", json={"original_url": URL})
    code = response.json()["short_code"]
    assert re.fullmatch(r"[A-Za-z0-9]{6}", code)
    other = await client.get(f"https://demo.example.org/api/links/{code}")
    assert other.json()["short_url"] == f"https://demo.example.org/r/{code}"


async def test_conflicting_code(client):
    await client.post("/api/links", json=DATA)
    result = await client.post("/api/links", json={**DATA, "original_url": "https://example.com/"})
    assert result.status_code == 409
    assert result.json()["detail"]
    assert (await client.get("/api/links/my-link")).json()["original_url"] == URL


async def test_code_exhaustion(client, monkeypatch):
    await client.post("/api/links", json=DATA)
    monkeypatch.setattr(services, "generate_code", lambda: "my-link")
    result = await client.post("/api/links", json={"original_url": URL})
    assert result.status_code == 503
    assert result.json()["detail"]


@pytest.mark.parametrize("payload", [
    {}, {"original_url": "ftp://example.org"}, {"original_url": ""},
    {**DATA, "custom_code": "bad/code"}, {**DATA, "custom_code": ""},
    {**DATA, "clicks": 99},
])
async def test_validation(client, payload):
    result = await client.post("/api/links", json=payload)
    assert result.status_code == 422
    assert result.json()["detail"]
    assert (await client.get("/api/links")).json() == []


@pytest.mark.parametrize("method,path", [
    ("GET", "/api/links/unknown"), ("GET", "/r/unknown"), ("DELETE", "/api/links/unknown"),
])
async def test_not_found(client, method, path):
    response = await client.request(method, path)
    assert response.status_code == 404
    assert response.json()["detail"]


async def test_pagination(client):
    for code in ("first", "second", "third"):
        await client.post("/api/links", json={**DATA, "custom_code": code})
    result = await client.get("/api/links?offset=1&limit=1")
    assert [item["short_code"] for item in result.json()] == ["second"]
    for params in ("limit=0", "limit=101", "offset=-1"):
        assert (await client.get("/api/links?" + params)).status_code == 422


@pytest.mark.parametrize("method", ["POST", "DELETE"])
async def test_cors_preflight(client, method):
    result = await client.options("/api/links", headers={
        "Origin": ORIGIN, "Access-Control-Request-Method": method,
        "Access-Control-Request-Headers": "content-type",
    })
    assert result.status_code == 200
    assert result.headers["access-control-allow-origin"] == ORIGIN
    assert method in result.headers["access-control-allow-methods"]


async def test_cors_actual(client):
    for origin in (ORIGIN, "http://localhost:5173", "http://127.0.0.1:5173"):
        result = await client.get("/health", headers={"Origin": origin})
        assert result.headers["access-control-allow-origin"] == origin
    other = await client.get("/health", headers={"Origin": "https://other.example"})
    assert "access-control-allow-origin" not in other.headers


async def test_openapi_and_docs(client):
    schema = (await client.get("/openapi.json")).json()
    paths = schema["paths"]
    assert "201" in paths["/api/links"]["post"]["responses"]
    assert "204" in paths["/api/links/{code}"]["delete"]["responses"]
    assert "Location" in paths["/r/{code}"]["get"]["responses"]["302"]["headers"]
    assert "swagger-ui" in (await client.get("/docs")).text
    assert (await client.get("/redoc")).status_code == 200


def test_db_startup_error(tmp_path):
    # SQLite не может открыть каталог в качестве файла БД.
    with pytest.raises(OperationalError):
        init_database(tmp_path)
