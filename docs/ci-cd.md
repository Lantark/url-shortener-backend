# ЛР №6. Автоматическое тестирование и публикация

## Что запускается

| Файл | Событие | Результат |
|---|---|---|
| `.github/workflows/ci.yml` | Создание и обновление Pull Request, а также вызов из другого процесса | Pytest и таблица покрытия кода |
| `.github/workflows/publish-docs.yml` | Push в main или ручной запуск на main | Страница Swagger UI в GitHub Pages |
| `.github/workflows/publish-docker.yml` | Push в main или ручной запуск на main | Проверенный образ в GHCR |

В Pull Request запускаются только тесты. Задание получает доступ на чтение
репозитория. Каждая публикация самостоятельно вызывает ci.yml через
workflow_call и продолжает работу только после успешной проверки коммита.
Поэтому после слияния в main во вкладке Actions ожидаются два запуска
с отдельными этапами тестирования. Сбой Pages не препятствует публикации
исправного контейнера, и наоборот.

Тесты на Linux используют Python 3.11. Файл requirements-ci.txt подключает
зависимости контейнера из requirements-docker.txt, а также HTTPX, pytest и
pytest-cov. Автоматическая проверка завершается ошибкой при падении тестов.
Покрытие выводится в журнал, минимальный порог не установлен.

Процесс публикации документации формирует актуальную спецификацию командой
`python -m scripts.export_openapi --site`. На Pages передаётся только каталог
build/pages. Право на публикацию сайта выдаётся заданию deploy.

Процесс публикации образа собирает Dockerfile и запускает полученный образ
через Compose. Сценарий check_api проверяет HTTP-запросы к контейнеру.
Сценарий check_volume пересоздаёт контейнер и проверяет сохранение ссылки
и счётчика в томе. Оба сценария выполняются на машине GitHub Actions.
После успеха тот же образ получает теги latest и sha-<полный SHA коммита>.
Для входа используется встроенный GITHUB_TOKEN с правом packages: write
в задании publish. Отдельные пароли и токены в репозиторий добавлять не нужно.

## Первый запуск на Windows 11

1. На [странице настроек Pages](https://github.com/Lantark/url-shortener-backend/settings/pages)
   установите Source → GitHub Actions. Готовый шаблон создавать не требуется.
2. В корне проекта на ветке main проверьте `git status`. Если есть изменения
   от этапа 9, сначала сохраните их в Git. Переключитесь на новую ветку
   и добавьте файлы этапа 10 из архива в корень проекта.

```powershell
git switch -c feature/lr6-ci-cd
Get-ChildItem -Force .github\workflows
python -m pytest -q --cov=app --cov-report=term-missing
git add .github/workflows/ci.yml .github/workflows/publish-docs.yml .github/workflows/publish-docker.yml requirements-ci.txt docs/ci-cd.md
git diff --cached --stat
git commit -m "Test pull requests and publish Swagger UI and Docker image"
git push -u origin feature/lr6-ci-cd
```

3. Создайте [Pull Request в main](https://github.com/Lantark/url-shortener-backend/compare/main...feature/lr6-ci-cd?expand=1).
   Проверьте результат Pytest в Checks. При ошибке откройте первый упавший
   шаг, исправьте причину и отправьте новый коммит в ту же ветку.
4. После успешного CI выполните Merge pull request и Confirm merge.
   Если выбрано слияние с объединением коммитов, используйте соответствующую
   кнопку подтверждения. Проверьте [запуски Actions](https://github.com/Lantark/url-shortener-backend/actions).
5. Обновите локальную ветку после слияния.

```powershell
git switch main
git pull --ff-only origin main
```

## Проверка результатов

- Откройте ссылку, которую вернуло задание Deploy to GitHub Pages.
  Ожидаемый адрес — [документация](https://lantark.github.io/url-shortener-backend/).
  Укажите его в About → Website репозитория. Проверьте, что отображены
  все операции API и доступен файл openapi.json. Для выполнения запросов
  к localhost запустите сервер на компьютере, где открыт браузер.
- В разделе Packages выберите url-shortener-backend. В Package settings
  проверьте видимость пакета. Для скачивания без авторизации нужен Public.
  Перед изменением проверьте имя и содержимое пакета. После выбора
  Public вернуться к Private нельзя.
- На компьютере без авторизации в GHCR проверьте получение образа и запуск
  на свободном порту. Порт 8002 позволяет оставить локальный Compose на 8001.

```powershell
docker pull ghcr.io/lantark/url-shortener-backend:latest
docker run --rm -d --name lr6-ghcr-check -p 127.0.0.1:8002:8000 ghcr.io/lantark/url-shortener-backend:latest
docker logs lr6-ghcr-check
```

После запуска Uvicorn выполните проверку из корня проекта с активным venv.

```powershell
python -m scripts.check_api --base-url http://127.0.0.1:8002
docker stop lr6-ghcr-check
```

Для повторной публикации после исправления настроек выберите нужный
процесс в Actions, нажмите Run workflow и укажите ветку main.

## Иллюстрации к отчёту

- 39_pages_source.png — выбранный источник GitHub Actions.
- 40_pull_request.png — ветки, название PR и результат проверки.
- 41_ci_tests.png — число тестов и таблица покрытия из журнала CI.
- 42_pages_deploy.png — успешная публикация и URL сайта.
- 43_docker_publish.png — проверка контейнера и отправка в GHCR.
- 44_public_package.png — видимость пакета и оба тега.
- 45_swagger_pages.png — опубликованный Swagger UI с адресной строкой.
- 46_ghcr_pull.png — скачивание без авторизации и проверка контейнера.

## Справка

- [Повторное использование процессов GitHub Actions](https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows)
- [Публикация с помощью GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages)
- [GitHub Container Registry](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry)
- [Видимость пакетов](https://docs.github.com/en/packages/learn-github-packages/configuring-a-packages-access-control-and-visibility)
