"""Telegram notification bridge for the FastAPI process (aiogram + aiohttp)."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable

from aiogram import Bot
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer
from aiogram.types import InlineKeyboardMarkup

from app.config import ADMIN_IDS, BOT_API_BASE, BOT_TOKEN

logger = logging.getLogger("jackpot.notify")

_bot: Bot | None = None


def get_bot() -> Bot | None:
    if not BOT_TOKEN:
        return None
    global _bot
    if _bot is None:
        session = AiohttpSession(api=TelegramAPIServer.from_base(BOT_API_BASE))
        _bot = Bot(token=BOT_TOKEN, session=session)
    return _bot


async def send_message(
    chat_id: int,
    text: str,
    reply_markup: InlineKeyboardMarkup | None = None,
    parse_mode: str | None = None,
) -> bool:
    bot = get_bot()
    if bot is None:
        logger.warning("notification skipped: BOT_TOKEN is not configured")
        return False
    try:
        await asyncio.wait_for(
            bot.send_message(
                chat_id=chat_id,
                text=text,
                reply_markup=reply_markup,
                parse_mode=parse_mode,
            ),
            timeout=1.5,
        )
        return True
    except asyncio.TimeoutError:
        logger.warning("Telegram notification to %s timed out", chat_id)
        return False
    except Exception:
        logger.exception("failed to send Telegram message to %s", chat_id)
        return False


async def notify_admins(text: str, reply_markup: InlineKeyboardMarkup | None = None) -> bool:
    results: list[Awaitable[bool]] = []
    for admin_id in sorted(ADMIN_IDS):
        results.append(send_message(admin_id, text, reply_markup))
    if not results:
        return False
    import asyncio

    delivered = await asyncio.gather(*results)
    return any(delivered)


async def close_bot() -> None:
    global _bot
    if _bot is not None:
        try:
            await _bot.session.close()
        except Exception:
            logger.exception("failed to close notification bot session")
        _bot = None
