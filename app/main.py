from fastapi import FastAPI

app = FastAPI(
    title="URL Shortener API",
    description="REST API сервиса сокращения ссылок",
    version="1.0.0",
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
