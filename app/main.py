import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import services
from app.config import database_path
from app.database import init_database
from app.routers.links import router


@asynccontextmanager
async def lifespan(app: FastAPI):
    engine = init_database(database_path())
    app.state.engine = engine
    try:
        yield
    finally:
        engine.dispose()


app = FastAPI(
    title="URL Shortener API",
    description=(
        "Создание коротких ссылок, просмотр статистики и удаление. "
        "Для проверки перехода откройте short_url в браузере."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# Origin содержит схему, домен и порт, без пути репозитория GitHub Pages.
default_origins = "https://lantark.github.io,http://localhost:5173,http://127.0.0.1:5173"
origins = os.getenv("SHORTENER_CORS_ORIGINS", default_origins)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[item.strip() for item in origins.split(",") if item.strip()],
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type"],
)

error_status = {
    services.LinkNotFoundError: 404,
    services.CodeTakenError: 409,
    services.CodeGenerationError: 503,
}


async def service_error(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=error_status[type(exc)], content={"detail": str(exc)})


for error in error_status:
    app.add_exception_handler(error, service_error)


@app.get("/", tags=["General"], summary="Получить сведения о сервисе")
def root():
    return {
        "service": "URL Shortener",
        "version": app.version,
        "documentation": "/docs",
    }


@app.get("/health", tags=["General"], summary="Проверить доступность API")
def health_check():
    return {"status": "ok"}


app.include_router(router)
