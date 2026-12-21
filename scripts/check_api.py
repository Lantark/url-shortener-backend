"""Проверка запущенного сервера. Запуск: python -m scripts.check_api"""

import argparse

import httpx


def check(response: httpx.Response, expected: int) -> httpx.Response:
    request = response.request
    print(f"{request.method:6} {request.url.path:26} {response.status_code}")
    if response.status_code != expected:
        raise RuntimeError(f"Ожидался статус {expected}. Ответ: {response.text[:300]}")
    return response


def main():
    parser = argparse.ArgumentParser(description="Проверка URL Shortener API")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    base = parser.parse_args().base_url.rstrip("/")
    target = "https://example.org/catalog?page=2#items"
    with httpx.Client(base_url=base, follow_redirects=False, timeout=10, trust_env=False) as client:
        check(client.get("/health"), 200)
        created = check(client.post("/api/links", json={"original_url": target}), 201)
        link = created.json()
        code = link["short_code"]
        path = f"/api/links/{code}"
        try:
            print("Короткий адрес:", link["short_url"])
            if link["short_url"] != f"{base}/r/{code}":
                raise RuntimeError("Короткий адрес не соответствует адресу сервера")
            check(client.get("/api/links"), 200)
            if check(client.get(path), 200).json()["clicks"] != 0:
                raise RuntimeError("Начальное значение счётчика должно быть 0")
            redirect = check(client.get(f"/r/{code}"), 302)
            print("Location:", redirect.headers.get("location"))
            if redirect.headers.get("location") != target:
                raise RuntimeError("Неверный адрес перенаправления")
            stats = check(client.get(path), 200).json()
            print("Переходов:", stats["clicks"])
            if stats["clicks"] != 1:
                raise RuntimeError("После перехода ожидается один просмотр")
        finally:
            # Удаляем только ссылку, созданную этим запуском.
            check(client.delete(path), 204)
        check(client.get(path), 404)
        print("Проверка пройдена. Тестовая ссылка удалена.")


if __name__ == "__main__":
    main()
