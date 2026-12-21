# URL Shortener Backend

Сервер сокращает HTTP- и HTTPS-адреса, перенаправляет по короткому коду и считает переходы. Реализован на Python 3.11, FastAPI, SQLAlchemy и SQLite. Лабораторная работа № 6 по разработке серверного приложения с CI/CD.

[Swagger UI](https://lantark.github.io/url-shortener-backend/) · [OpenAPI JSON](https://lantark.github.io/url-shortener-backend/openapi.json) · [GitHub Actions](https://github.com/Lantark/url-shortener-backend/actions)

## Запуск готового образа

В Windows 11 запустите Docker Desktop в режиме Linux-контейнеров. Для запуска образа не нужны локальные Python, Git и учётная запись GHCR.

```powershell
docker pull ghcr.io/lantark/url-shortener-backend:latest
docker run -d --name lr6-demo -p 127.0.0.1:8002:8000 -v lr6-demo-data:/app/data ghcr.io/lantark/url-shortener-backend:latest
docker logs lr6-demo
```

После появления сообщения `Application startup complete` откройте [локальный Swagger UI](http://127.0.0.1:8002/docs). Для опубликованной документации и клиента ЛР № 7 укажите базовый адрес **http://127.0.0.1:8002**. Путь `/docs` к нему добавлять не нужно. При подключении через GitHub Pages браузер может запросить доступ к локальной сети.

Проверьте сервер в PowerShell.

```powershell
Invoke-RestMethod http://127.0.0.1:8002/health
```

Ожидается значение `ok` в поле `status`. Для остановки и повторного запуска используйте `docker stop lr6-demo` и `docker start lr6-demo`. Чтобы пересоздать контейнер, остановите его, выполните `docker rm lr6-demo` и повторите команду запуска с тем же томом. Рабочий файл SQLite хранится в томе `lr6-demo-data`.

## Проверка функций в PowerShell

В примере автоматически создаётся свободный код. Запрос к короткому адресу возвращает 302. Команда curl.exe без параметра -L показывает Location и не обращается к конечному сайту.

```powershell
$api = "http://127.0.0.1:8002"
$body = @{ original_url = "https://example.org/catalog?page=2#items" } | ConvertTo-Json
$link = Invoke-RestMethod -Method Post -Uri "$api/api/links" -ContentType "application/json" -Body $body
$link
curl.exe -i $link.short_url
Invoke-RestMethod "$api/api/links/$($link.short_code)"
Invoke-RestMethod -Method Delete -Uri "$api/api/links/$($link.short_code)"
```

После одного перехода поле `clicks` равно 1. Запрос статистики не увеличивает счётчик. Последняя команда удаляет только запись из примера.

| Метод | Путь | Назначение | Ответ |
|---|---|---|---|
| GET | `/` | Сведения о сервере | 200 |
| GET | `/health` | Доступность | 200 |
| POST | `/api/links` | Создание короткой ссылки | 201 |
| GET | `/api/links` | Список от новых записей к старым | 200 |
| GET | `/api/links/{code}` | Данные ссылки и статистика | 200 |
| GET | `/r/{code}` | Учёт перехода и перенаправление | 302 |
| DELETE | `/api/links/{code}` | Удаление без тела ответа | 204 |

Для собственного кода передайте поле `custom_code` в JSON. Допустимы 1–32 символа из набора A–Z, a–z, 0–9, дефис и подчёркивание. Регистр учитывается. Для генерации кода из шести символов пропустите поле или передайте null. Список поддерживает `offset` от 0 и `limit` от 1 до 100.

Ошибки API включают 404 для отсутствующего кода, 409 для занятого имени, 422 для некорректных данных и 503 при исчерпании попыток генерации.

## Разработка и тестирование

Если репозиторий уже скачан, перейдите в его каталог и пропустите первые две команды.

```powershell
git clone https://github.com/Lantark/url-shortener-backend.git
Set-Location url-shortener-backend
py -3.11 -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\venv\Scripts\python.exe -m pytest -q --cov=app --cov-report=term-missing
.\venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Локальный Uvicorn использует порт 8000 и базу `data/links.db`. Тесты создают собственные временные базы. Другой путь к рабочей базе можно задать переменной `SHORTENER_DB_PATH` до запуска.

### Сборка из исходников через Docker Compose

```powershell
docker compose up -d --build --wait
docker compose ps
.\venv\Scripts\python.exe -m scripts.check_api --base-url http://127.0.0.1:8001
.\venv\Scripts\python.exe -m scripts.check_volume
docker compose down
```

Compose использует порт 8001 и отдельный том. Проверка тома пересоздаёт контейнер сервиса api, сверяет сохранённую запись и удаляет её. Команда `docker compose down` сохраняет том. Для изменения порта задайте `SHORTENER_PORT` и скорректируйте адрес проверки.

### Статическая документация

```powershell
.\venv\Scripts\python.exe -m scripts.export_openapi --site
.\venv\Scripts\python.exe -m http.server 5173 --bind 127.0.0.1 --directory build/pages
```

Откройте [страницу документации](http://127.0.0.1:5173/) и укажите адрес запущенного API. Для обновления отслеживаемого файла docs/openapi.json выполните экспорт без флага `--site`.

### Публикация

- [ci.yml](.github/workflows/ci.yml) запускает Pytest и выводит покрытие при создании и обновлении Pull Request.
- [publish-docs.yml](.github/workflows/publish-docs.yml) после успешных тестов в main генерирует и публикует статический сайт.
- [publish-docker.yml](.github/workflows/publish-docker.yml) проверяет API и сохранение данных при пересоздании контейнера. Проверенный образ отправляется в GHCR с тегами `latest` и `sha-<полный SHA коммита>`.

По умолчанию CORS разрешает источник GitHub Pages владельца Lantark и локальные адреса localhost и 127.0.0.1 с портом 5173. Переменная `SHORTENER_CORS_ORIGINS` заменяет список значениями через запятую. Учебный сервис работает без авторизации. Пользователи с доступом к API могут просматривать и удалять все ссылки.

[Настройка Docker](docs/docker.md) · [Тестирование API](docs/api.md) · [Публикация документации](docs/swagger.md) · [Пайплайны](docs/ci-cd.md)
