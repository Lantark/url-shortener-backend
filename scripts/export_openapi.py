"""Экспорт OpenAPI без запуска Uvicorn и без создания базы SQLite."""

import argparse
import json
from copy import deepcopy
from pathlib import Path
from shutil import copy2, copytree

from app.main import app

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
SITE = ROOT / "build" / "pages"


def build_spec() -> dict:
    # Не меняем кэш FastAPI и адрес сервера встроенной страницы /docs.
    spec = deepcopy(app.openapi())
    spec["servers"] = [
        {"url": "http://127.0.0.1:8001", "description": "Docker Compose"},
        {"url": "http://127.0.0.1:8000", "description": "Uvicorn"},
    ]
    spec["tags"] = [{"name": "Links"}, {"name": "General"}]
    paths = spec["paths"]
    create = paths["/api/links"]["post"]
    address = "https://example.org/catalog?page=2#items"
    body = create["requestBody"]["content"]["application/json"]
    body["examples"] = {
        "auto": {"summary": "Случайный код", "value": {"original_url": address}},
        "custom": {
            "summary": "Свой код",
            "value": {"original_url": address, "custom_code": "lab6-demo"},
        },
    }
    response = {
        "id": 1, "original_url": address, "short_code": "lab6-demo",
        "short_url": "http://127.0.0.1:8001/r/lab6-demo", "clicks": 0,
        "created_at": "2026-12-21T05:00:00Z", "last_accessed_at": None,
    }
    stats = {**response, "clicks": 1, "last_accessed_at": "2026-12-21T05:01:00Z"}
    examples = [
        ("/api/links", "post", "201", "Ссылка создана", response),
        ("/api/links", "get", "200", "Список ссылок", [stats]),
        ("/api/links/{code}", "get", "200", "Статистика ссылки", stats),
        ("/health", "get", "200", "Сервер доступен", {"status": "ok"}),
        ("/", "get", "200", "Сведения о сервере",
         {"service": "URL Shortener", "version": app.version, "documentation": "/docs"}),
    ]
    for path, method, status, title, example in examples:
        result = paths[path][method]["responses"][status]
        result["description"] = title
        result["content"]["application/json"]["example"] = example
    paths["/api/links/{code}"]["delete"]["responses"]["204"]["description"] = (
        "Ссылка удалена. Тело ответа пустое."
    )
    paths["/r/{code}"]["get"]["description"] = (
        "Каждый GET увеличивает счётчик. Чтобы увидеть ответ 302, "
        "выполните curl.exe -i для short_url без параметра -L. "
        "Браузер может автоматически перейти по ссылке и скрыть ответ из-за CORS."
    )
    return spec


def export_docs(destination: Path) -> Path:
    destination.mkdir(parents=True, exist_ok=True)
    if destination.resolve() != DOCS.resolve():
        copy2(DOCS / "index.html", destination / "index.html")
        copytree(DOCS / "assets", destination / "assets", dirs_exist_ok=True)
    target = destination / "openapi.json"
    target.write_text(
        json.dumps(build_spec(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8", newline="\n",
    )
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", action="store_true", help="Собрать сайт в build/pages")
    args = parser.parse_args()
    print("OpenAPI:", export_docs(SITE if args.site else DOCS))
