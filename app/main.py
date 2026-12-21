from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import database_path
from app.database import init_database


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
    description="REST API сервиса сокращения ссылок",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/", tags=["General"])
def root():
    return {
        "service": "URL Shortener",
        "version": "1.0.0",
        "documentation": "/docs",
    }


@app.get("/health", tags=["General"])
def health_check():
    return {"status": "ok"}
