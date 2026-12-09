"""Pyrogram userbot that receives NFT gift payments for Jackpot Casino.

The userbot watches for collectible gift messages containing ``#CODE``. It
prices the gift through ``app.gift_market`` (base price + backdrop/model/pattern
modifiers), claims the matching ``PaymentCode`` row, credits stars to the app
user and sends a confirmation DM.

Required env:
    USERBOT_API_ID, USERBOT_API_HASH, USERBOT_PHONE
Optional:
    USERBOT_PHONE_CODE  first-login confirmation code (do not commit)
    USERBOT_SESSION     session file name (default: userbot.session)
    USERBOT_TARGET_BOT  bot username shown to users (default: jackpotcas)
"""

from __future__ import annotations

import asyncio
import logging
import os
import re
from typing import Any

from sqlalchemy import select, update

from app.config import (
    USERBOT_API_HASH,
    USERBOT_API_ID,
    USERBOT_ENABLED,
    USERBOT_PHONE,
    USERBOT_PHONE_CODE,
    USERBOT_SESSION,
    USERBOT_TARGET_BOT,
)
from app.database import SessionLocal, init_db
from app.gift_market import price_for_gift
from app.models import PaymentCode, User, utcnow
from app.services import log_transaction

logger = logging.getLogger("jackpotcasino.userbot")

_client = None
CODE_RE = re.compile(r"#\s*([A-Z0-9]{4})", re.IGNORECASE)


def _extract_gift(message: Any) -> Any | None:
    for attr in ("gift", "upgraded_gift", "star_gift"):
        gift = getattr(message, attr, None)
        if gift is not None:
            return gift
    service = getattr(message, "service", None)
    if service is not None:
        gift = getattr(service, "gift", None) or getattr(service, "star_gift", None)
        if gift is not None:
            return gift
    return None


def _gift_name(gift: Any) -> str:
    for attr in ("name", "title"):
        value = getattr(gift, attr, None)
        if isinstance(value, str) and value.strip():
            return value.strip()
    sticker = getattr(gift, "sticker", None)
    if sticker is not None:
        for attr in ("emoji", "short_name", "file_name"):
            value = getattr(sticker, attr, None)
            if value:
                return str(value)
    return "Gift"


def _attributes_payload(gift: Any) -> list[dict[str, Any]]:
    attrs = getattr(gift, "attributes", None) or []
    if isinstance(attrs, dict):
        attrs = attrs.get("items") or attrs.get("attributes") or []
    payload: list[dict[str, Any]] = []
    for attr in attrs:
        if isinstance(attr, dict):
            item = {
                "type": str(attr.get("type") or attr.get("attribute_type") or ""),
                "name": attr.get("name"),
                "rarity": attr.get("rarity"),
            }
        else:
            item = {
                "type": str(getattr(attr, "type", "") or getattr(attr, "attribute_type", "") or ""),
                "name": getattr(attr, "name", None),
                "rarity": getattr(attr, "rarity", None),
            }
        payload.append({key: value for key, value in item.items() if value is not None})
    return payload


def _find_code(message: Any, gift: Any) -> str | None:
    texts = [
        getattr(message, "text", None),
        getattr(message, "caption", None),
        getattr(gift, "caption", None),
    ]
    for text in texts:
        if not text:
            continue
        match = CODE_RE.search(str(text))
        if match:
            return match.group(1).upper()
    return None


async def _claim_payment(
    *,
    code: str,
    gift_name: str,
    attributes: list[dict[str, Any]],
    sender_id: int | None,
    message_id: int | None,
) -> tuple[int, int] | None:
    priced = price_for_gift(gift_name, attributes)
    stars = int(priced["price"])

    async with SessionLocal() as db:
        result = await db.execute(
            select(PaymentCode).where(PaymentCode.code == code, PaymentCode.status == "pending")
        )
        payment = result.scalar_one_or_none()
        if payment is None:
            return None

        payment.status = "claimed"
        payment.gift_name = gift_name
        payment.attributes = {"items": attributes, "priced": priced}
        payment.stars = stars
        payment.sender_id = sender_id
        payment.message_id = message_id
        payment.claimed_at = utcnow()

        await db.execute(update(User).where(User.id == payment.user_id).values(balance=User.balance + stars))
        log_transaction(
            db,
            payment.user_id,
            "deposit_gift",
            stars,
            gift_name=gift_name,
            ref_id=code,
            detail={"sender_id": sender_id, "message_id": message_id, "priced": priced},
        )
        await db.commit()
        return payment.user_id, stars


async def handle_message(client: Any, message: Any) -> None:
    gift = _extract_gift(message)
    if gift is None:
        return

    code = _find_code(message, gift)
    if code is None:
        logger.info("gift without payment code ignored: chat=%s message=%s", getattr(getattr(message, "chat", None), "id", None), getattr(message, "id", None))
        return

    gift_name = _gift_name(gift)
    attributes = _attributes_payload(gift)
    sender = getattr(message, "from_user", None)
    sender_id = getattr(sender, "id", None)
    message_id = getattr(message, "id", None)

    try:
        claimed = await _claim_payment(
            code=code,
            gift_name=gift_name,
            attributes=attributes,
            sender_id=sender_id,
            message_id=message_id,
        )
    except Exception:
        logger.exception("failed to claim payment code %s", code)
        return

    if claimed is None:
        logger.warning("payment code %s not found or already used (gift=%s sender=%s)", code, gift_name, sender_id)
        try:
            await message.reply("❌ Код не найден или уже использован. Сгенерируйте новый в приложении.")
        except Exception:
            logger.debug("could not reply to unknown payment code", exc_info=True)
        return

    user_id, stars = claimed
    logger.info("payment code %s claimed: user=%s gift=%s stars=%s", code, user_id, gift_name, stars)
    try:
        await client.send_message(
            user_id,
            f"✅ Платёж получен: {gift_name}\nЗачислено {stars} ⭐ на баланс Jackpot Casino.",
        )
    except Exception:
        logger.warning("could not DM user %s about payment %s", user_id, code, exc_info=True)
    try:
        await message.reply(f"✅ Код {code} принят. {stars} ⭐ зачислены игроку.")
    except Exception:
        logger.debug("could not reply to payment message", exc_info=True)


async def _authorize(client: Any) -> Any:
    await client.connect()
    if await client.is_authorized():
        return await client.get_me()
    if not USERBOT_PHONE:
        raise RuntimeError("USERBOT_PHONE is not configured")
    if not USERBOT_PHONE_CODE:
        raise RuntimeError("USERBOT_PHONE_CODE is required for first login")

    sent = await client.send_code(USERBOT_PHONE)
    phone_code_hash = getattr(sent, "phone_code_hash", None)
    if not phone_code_hash:
        raise RuntimeError("send_code did not return phone_code_hash")
    await client.sign_in(USERBOT_PHONE, phone_code_hash, USERBOT_PHONE_CODE)
    return await client.get_me()


async def start_userbot() -> Any | None:
    global _client
    if not USERBOT_ENABLED:
        logger.info("userbot disabled by USERBOT_ENABLED=0")
        return None
    if not (USERBOT_API_ID and USERBOT_API_HASH):
        logger.warning("userbot disabled: USERBOT_API_ID/USERBOT_API_HASH are not configured")
        return None
    if _client is not None:
        return _client

    try:
        from pyrogram import Client, filters
    except Exception as error:
        logger.error("pyrogram is not installed: %s", error)
        return None

    client = Client(
        name=USERBOT_SESSION,
        api_id=int(USERBOT_API_ID),
        api_hash=USERBOT_API_HASH,
        phone_number=USERBOT_PHONE or None,
        workdir=os.getcwd(),
    )

    @client.on_message()
    async def _on_message(_, message):
        await handle_message(client, message)

    try:
        await init_db()
        me = await _authorize(client)
    except Exception:
        logger.exception("userbot authorization failed")
        try:
            await client.disconnect()
        except Exception:
            pass
        return None

    _client = client
    logger.info("userbot connected: @%s id=%s target=@%s", getattr(me, "username", None), getattr(me, "id", None), USERBOT_TARGET_BOT)
    return client


async def stop_userbot() -> None:
    global _client
    client = _client
    _client = None
    if client is None:
        return
    try:
        await client.stop()
    except Exception:
        logger.exception("failed to stop userbot")


async def run_forever() -> None:
    client = await start_userbot()
    if client is None:
        return
    try:
        await asyncio.Event().wait()
    finally:
        await stop_userbot()
