"""Проверка сохранения SQLite при пересоздании сервиса api в Docker Compose."""

from pathlib import Path
import subprocess

import httpx

ROOT = Path(__file__).resolve().parents[1]
TARGET = "https://example.org/volume-check?lab=6#demo"


def compose(*args: str) -> str:
    command = ["docker", "compose", "-f", "compose.yaml", *args]
    return subprocess.run(
        command, cwd=ROOT, stdout=subprocess.PIPE, text=True, check=True
    ).stdout.strip()


def container_id() -> str:
    value = compose("ps", "-q", "api")
    if len(value.splitlines()) != 1:
        raise RuntimeError("Сначала запустите docker compose up -d --build --wait")
    return value


def base_url() -> str:
    address = compose("port", "api", "8000")
    if not address.startswith("127.0.0.1:"):
        raise RuntimeError(f"Неожиданный адрес сервиса: {address}")
    return "http://" + address


def verify() -> None:
    old = container_id()
    print("Первый контейнер:", old[:12], flush=True)
    with httpx.Client(base_url=base_url(), trust_env=False, timeout=10) as client:
        response = client.post("/api/links", json={"original_url": TARGET})
        response.raise_for_status()
        link = response.json()
        code = link["short_code"]
        print("Создана ссылка:", link["short_url"], flush=True)
        redirect = client.get(f"/r/{code}", follow_redirects=False)
        if redirect.status_code != 302 or redirect.headers.get("location") != TARGET:
            raise RuntimeError("Сервис не вернул ожидаемое перенаправление")

    # Именованный том остаётся подключённым к новому контейнеру.
    compose("up", "-d", "--no-deps", "--no-build", "--force-recreate",
            "--wait", "--wait-timeout", "90", "api")
    new = container_id()
    print("Новый контейнер:", new[:12])
    if old == new:
        raise RuntimeError("Идентификатор контейнера не изменился")

    path = f"/api/links/{code}"
    with httpx.Client(base_url=base_url(), trust_env=False, timeout=10) as client:
        response = client.get(path)
        response.raise_for_status()
        saved = response.json()
        keys = ("id", "short_code", "original_url", "created_at")
        if any(saved[key] != link[key] for key in keys) or saved["clicks"] != 1:
            raise RuntimeError("Содержимое записи после пересоздания не совпало")
        print("Код после пересоздания:", saved["short_code"])
        print("Сохранённое число переходов:", saved["clicks"])
        if client.delete(path).status_code != 204:
            raise RuntimeError("Не удалось убрать тестовую ссылку")
    print("Проверка пройдена. Тестовая ссылка удалена.")


if __name__ == "__main__":
    try:
        verify()
    except (OSError, subprocess.CalledProcessError, httpx.HTTPError, RuntimeError) as exc:
        raise SystemExit(f"Проверка прервана: {exc}") from exc
