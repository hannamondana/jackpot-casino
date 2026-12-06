"""JACKPOT CASINO backend entrypoint."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.api.admin import router as admin_router
from app.api.games import router as games_router
from app.api.users import router as users_router
from app.database import init_db
from app.notify import close_bot


@asynccontextmanager
async def lifespan(_: FastAPI):
    await init_db()
    yield
    await close_bot()


app = FastAPI(
    title="JACKPOT CASINO API",
    description="Кейсы, мины и остальные столы. Серверные исходы, Telegram initData, SQLAlchemy async.",
    version="2.0.0",
    lifespan=lifespan,
)

origins = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173",
).split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in origins if origin.strip()],
    allow_origin_regex=os.getenv("CORS_ORIGIN_REGEX", r"https?://(localhost|127\.0\.0\.1)(:\d+)?"),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=[
        "Content-Type",
        "Authorization",
        "X-Telegram-Init-Data",
        "X-Dev-Token",
        "X-Dev-User-Id",
    ],
    expose_headers=["Retry-After"],
    max_age=600,
)

# 1. Сначала подключаем API-роуты
app.include_router(games_router)
app.include_router(users_router)
app.include_router(admin_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "JACKPOT CASINO API", "version": "2.0.0"}


@app.get("/api/health")
def api_health() -> dict[str, str]:
    return {"status": "ok", "service": "JACKPOT CASINO API", "version": "2.0.0"}


# 2. Раздача статики (Фронтенд)
FRONTEND_DIR = "/app/static"

if os.path.exists(FRONTEND_DIR):
    # Раздаем статические файлы (JS, CSS, картинки)
    if os.path.exists(os.path.join(FRONTEND_DIR, "assets")):
        app.mount("/assets", StaticFiles(directory=os.path.join(FRONTEND_DIR, "assets")), name="assets")
    
    # SPA Fallback: любой другой запрос отдаем index.html
    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        # Не перехватываем запросы к API и документации
        if full_path.startswith("api/") or full_path.startswith("docs") or full_path.startswith("openapi.json"):
            raise HTTPException(status_code=404)
            
        file_path = os.path.join(FRONTEND_DIR, full_path)
        if os.path.isfile(file_path):
            return FileResponse(file_path)
        return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))
else:
    # Заглушка, если фронта нет (чтобы локально не падало)
    @app.get("/")
    def root() -> dict[str, str]:
        return {
            "service": "JACKPOT CASINO API",
            "version": "2.0.0",
            "docs": "/docs",
            "health": "/health",
        }