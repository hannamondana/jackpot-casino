"""Telegram notification bridge for the FastAPI process (aiogram + aiohttp)."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable

from aiogram import Bot
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer
from aiogram.exceptions import TelegramRetryAfter
from aiogram.types import InlineKeyboardMarkup, LabeledPrice

from app.config import ADMIN_IDS, BOT_API_BASE, BOT_TOKEN

logger = logging.getLogger("jackpotcasino.notify")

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
    for attempt in range(4):
        try:
            await asyncio.wait_for(
                bot.send_message(
                    chat_id=chat_id,
                    text=text,
                    reply_markup=reply_markup,
                    parse_mode=parse_mode,
                ),
                timeout=4.0,
            )
            return True
        except TelegramRetryAfter as error:
            wait = int(getattr(error, "retry_after", 1) or 1)
            logger.warning("flood control to %s, retry in %ss", chat_id, wait)
            await asyncio.sleep(wait + 0.2)
        except asyncio.TimeoutError:
            logger.warning("Telegram notification to %s timed out", chat_id)
            return False
        except Exception:
            logger.exception("failed to send Telegram message to %s", chat_id)
            return False
    return False


async def send_stars_invoice(chat_id: int, amount: int, payload: str) -> bool:
    """Send a Telegram Stars (XTR) invoice directly to the user's chat."""
    bot = get_bot()
    if bot is None:
        raise RuntimeError("TELEGRAM_BOT_TOKEN не настроен")
    
    try:
        await asyncio.wait_for(
            bot.send_invoice(
                chat_id=chat_id,
                title="Пополнение Jackpot Casino",
                description=f"Пополнение баланса на {amount} звезд",
                payload=payload,
                provider_token="", # Для Stars пустая строка
                currency="XTR",
                prices=[LabeledPrice(label=f"{amount} ★", amount=amount)],
                start_parameter="deposit"
            ),
            timeout=5.0,
        )
        return True
    except Exception as e:
        logger.exception("Failed to send invoice to %s", chat_id)
        raise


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
