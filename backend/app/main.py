"""Jackpot Casino backend entrypoint."""

from __future__ import annotations

import os
import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.admin import router as admin_router
from app.api.games import router as games_router
from app.api.inventory import router as inventory_router
from app.api.users import router as users_router
from app.database import init_db
from app.notify import close_bot

# Импортируем бота и диспетчер для запуска в фоне
from app.bot.main import bot, main as run_bot
from app.userbot.main import run_forever as run_userbot, stop_userbot

# Built Vue bundle. In Docker it is /app/static; locally it is ../frontend/dist.
STATIC_DIR = Path(
    os.getenv(
        "FRONTEND_DIR",
        str(Path(__file__).resolve().parents[2] / "frontend" / "dist"),
    )
)
HAS_FRONTEND = (STATIC_DIR / "index.html").is_file()


@asynccontextmanager
async def lifespan(_: FastAPI):
    # 1. Инициализация БД
    await init_db()
    
    # 2. ЗАПУСК БОТА В ФОНОВОМ РЕЖИМЕ (только если задан TELEGRAM_BOT_TOKEN)
    polling_task = asyncio.create_task(run_bot()) if bot is not None else None
    userbot_task = asyncio.create_task(run_userbot())
    
    yield
    
    # 3. Остановка бота и юзербота при выключении сервера
    if polling_task is not None:
        polling_task.cancel()
    userbot_task.cancel()
    await stop_userbot()
    if bot is not None:
        await bot.session.close()
    await close_bot()


app = FastAPI(
    title="Jackpot Casino API",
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
        "X-NetGram-Auth",
        "X-Dev-Token",
        "X-Dev-User-Id",
    ],
    expose_headers=["Retry-After"],
    max_age=600,
)

app.include_router(games_router)
app.include_router(users_router)
app.include_router(inventory_router)
app.include_router(admin_router)

if HAS_FRONTEND:
    for folder in ("assets", "vendor", "gifts"):
        directory = STATIC_DIR / folder
        if directory.is_dir():
            app.mount(f"/{folder}", StaticFiles(directory=directory), name=folder)


@app.get("/", include_in_schema=False)
def root():
    if HAS_FRONTEND:
        return FileResponse(STATIC_DIR / "index.html")
    return {
        "service": "Jackpot Casino API",
        "version": "2.0.0",
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "Jackpot Casino API", "version": "2.0.0"}


@app.get("/api/health")
def api_health() -> dict[str, str]:
    return {"status": "ok", "service": "Jackpot Casino API", "version": "2.0.0"}


@app.get("/{full_path:path}", include_in_schema=False)
def spa_fallback(full_path: str):
    """Serve the Vue SPA for any non-API path (history routing)."""
    if not HAS_FRONTEND:
        raise HTTPException(status_code=404, detail="Фронтенд-статика не найдена")
    if full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail="Маршрут API не найден")

    candidate = (STATIC_DIR / full_path).resolve()
    if candidate.is_file() and STATIC_DIR.resolve() in candidate.parents:
        return FileResponse(candidate)

    return FileResponse(STATIC_DIR / "index.html")
