# ЛР №6. Запуск сервера в Docker Desktop

Откройте Docker Desktop в режиме Linux-контейнеров. Перейдите в корень
url-shortener-backend. В нём должны находиться Dockerfile, .dockerignore,
compose.yaml, requirements-docker.txt и каталог app с кодом этапов 3–5.

## 1. Проверка проекта перед сборкой

В PowerShell из корня репозитория с активным venv выполните

```powershell
python -m pytest --cov=app --cov-report=term-missing
docker compose config
```

Для данного набора файлов предусмотрено 53 теста. При ошибке сначала
проверьте, что файлы этапа 5 распакованы в корень проекта.
Для самой сборки и работы контейнера локальная установка Python не нужна.

## 2. Сборка и запуск

```powershell
docker compose build api
docker compose up -d --wait --wait-timeout 90 api
docker compose ps
docker compose images
docker compose logs --tail 30 api
```

Дождитесь статуса healthy. Если запуск завершился с ошибкой, выполните
`docker compose ps -a` и `docker compose logs --tail 80 api`.

Приложение внутри контейнера слушает порт 8000. На компьютере порт 8001
доступен только через 127.0.0.1. Локальный экземпляр на порту 8000 может
работать одновременно. Для изменения порта перед запуском задайте
`$env:SHORTENER_PORT = "8010"` и измените порт в адресах проверки.

## 3. Проверка API и Swagger UI

```powershell
Invoke-RestMethod "http://127.0.0.1:8001/health"
python -m scripts.check_api --base-url http://127.0.0.1:8001
```

Откройте [Swagger UI](http://127.0.0.1:8001/docs) и проверьте, что в разделе
Links доступны операции создания, чтения, удаления и перенаправления.
Для ручной проверки используйте docs/api.md, заменив внешний порт на 8001.
Созданные через API контейнера ссылки должны содержать этот порт.
Завершающий ответ 404 в check_api подтверждает удаление тестовой ссылки.

## 4. Сохранение данных

Файл /app/data/links.db находится в томе lr6-shortener_links-data.
Локальная база из папки data на компьютере остаётся отдельной.
При первом запуске новый том пуст. Не копируйте рабочую БД в образ.

```powershell
docker volume inspect lr6-shortener_links-data
python -m scripts.check_volume
docker compose ps
```

Скрипт на несколько секунд прерывает работу сервиса api этого проекта.
Он создаёт одну ссылку, учитывает один переход, пересоздаёт контейнер
с тем же томом и сверяет идентификатор записи, её код, адрес, дату создания
и счётчик. После успеха он удаляет созданную запись. При ошибке она может
остаться в БД. Скрипт не удаляет том и не останавливает другие проекты.

Чтобы остановить проект с сохранением данных, выполните

```powershell
docker compose down
```

Опция -v удаляет именованные тома проекта вместе с данными. Для обычной
остановки её использовать не следует.

## 5. Что входит в образ

Dockerfile использует python:3.11-slim, устанавливает зафиксированные зависимости
из requirements-docker.txt и запускает Uvicorn от UID 10001. В .dockerignore
выбраны только нужные для сборки файлы. Рабочая база, venv, настройки Git,
тесты и отчёты в образ не попадают. При добавлении новых импортов проверьте
список зависимостей Linux. Проверка HEALTHCHECK обращается к /health.

Для самостоятельной сборки по Dockerfile без Compose можно использовать
следующие команды. Это отдельный запуск с другим портом и отдельной БД.

```powershell
docker build -t url-shortener-backend:local .
docker run --rm -p 127.0.0.1:8002:8000 -v lr6-standalone-data:/app/data url-shortener-backend:local
```

## 6. Иллюстрации для отчёта

- 30_docker_build.png — окончание сборки и тег образа.
- 31_docker_status.png — вывод docker compose ps и docker compose images.
- 32_docker_swagger.png — Swagger UI с видимым портом 8001.
- 33_docker_api.png — вывод scripts.check_api с ответами сервера.
- 34_docker_volume.png — два разных идентификатора контейнера и сохранённый счётчик.

## 7. Коммит после успешной проверки

```powershell
git add Dockerfile .dockerignore compose.yaml requirements-docker.txt scripts/check_volume.py docs/docker.md
git status
git commit -m "Containerize FastAPI and verify SQLite volume persistence"
git push origin main
```
