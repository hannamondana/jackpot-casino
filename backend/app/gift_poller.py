"""Polls gifts owned by the casino payment account via NetGram Bot API.

``@jackpotcas`` is a regular user account, not a bot, so it cannot receive
Bot API updates. Instead the casino bot calls ``getUserGifts`` for that
account, finds new gifts carrying a ``#CODE`` comment, prices them through
``app.gift_market`` and credits the matching ``PaymentCode``.

Required env:
    GIFT_ACCOUNT_ID   NetGram user id of the payment account
Optional:
    GIFT_ACCOUNT_USERNAME  display name (default: jackpotcas)
    GIFT_POLL_SECONDS      poll interval (default: 20)
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import aiohttp
from sqlalchemy import select

from app.config import BOT_API_BASE, BOT_TOKEN, GIFT_ACCOUNT_ID, GIFT_ACCOUNT_USERNAME, GIFT_POLL_SECONDS
from app.database import SessionLocal, init_db
from app.gift_payments import (
    claim_gift_payment,
    describe_gift_payload,
    find_payment_code,
    owned_gift_payload,
    owned_gift_signature,
)
from app.models import GiftEvent
from app.notify import send_message

logger = logging.getLogger("jackpotcasino.giftpoller")

MAX_PAGES_PER_POLL = 10
REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=30)


async def _get_user_gifts(session: aiohttp.ClientSession, offset: str = "") -> dict[str, Any]:
    params: dict[str, Any] = {"user_id": GIFT_ACCOUNT_ID, "limit": 100, "offset": offset}
    url = f"{BOT_API_BASE}/bot{BOT_TOKEN}/getUserGifts"
    async with session.get(url, params=params) as response:
        data = await response.json(content_type=None)
    if not data.get("ok"):
        raise RuntimeError(f"getUserGifts failed: {data.get('description') or data}")
    return data.get("result") or {}


async def _seen_signatures(signatures: list[str]) -> set[str]:
    if not signatures:
        return set()
    async with SessionLocal() as db:
        result = await db.execute(select(GiftEvent.signature).where(GiftEvent.signature.in_(signatures)))
        return {row[0] for row in result.all()}


async def _record_event(
    signature: str,
    *,
    gift_type: str,
    gift_name: str,
    sender_id: int | None,
    send_date: int | None,
    code: str | None,
    stars: int,
    user_id: int | None,
    payload: dict[str, Any],
) -> None:
    async with SessionLocal() as db:
        db.add(
            GiftEvent(
                signature=signature,
                gift_type=gift_type,
                gift_name=gift_name[:128],
                sender_id=sender_id,
                send_date=send_date,
                code=code,
                stars=stars,
                user_id=user_id,
                payload=payload,
            )
        )
        await db.commit()


async def _process_owned_gift(owned: dict[str, Any]) -> None:
    signature = owned_gift_signature(owned)
    payload = owned_gift_payload(owned)
    described = describe_gift_payload(payload) if payload else None
    if described is None:
        return

    sender = owned.get("sender_user") or {}
    sender_id = sender.get("id") if isinstance(sender, dict) else None
    send_date = owned.get("send_date")
    gift_name = described["name"]
    stars = int(described["priced"]["price"])
    gift_type = str(owned.get("type") or "gift")[:16]

    code = find_payment_code(described["comment"], owned.get("text"))
    if code is None:
        await _record_event(
            signature,
            gift_type=gift_type,
            gift_name=gift_name,
            sender_id=sender_id,
            send_date=send_date,
            code=None,
            stars=0,
            user_id=None,
            payload=owned,
        )
        logger.info("gift without payment code recorded: %s from %s", gift_name, sender_id)
        return

    try:
        claimed = await claim_gift_payment(
            code=code,
            gift_name=gift_name,
            attributes=described["attributes"],
            priced=described["priced"],
            extra=described["extra"],
            stars=stars,
            sender_id=sender_id,
            message_id=None,
        )
    except Exception:
        logger.exception("failed to claim payment code %s from gift poll", code)
        return

    if claimed is None:
        await _record_event(
            signature,
            gift_type=gift_type,
            gift_name=gift_name,
            sender_id=sender_id,
            send_date=send_date,
            code=code,
            stars=0,
            user_id=None,
            payload=owned,
        )
        logger.warning("payment code %s invalid/used for gift %s", code, gift_name)
        if sender_id:
            await send_message(sender_id, "❌ Код не найден или уже использован. Сгенерируйте новый в приложении.")
        return

    user_id, _ = claimed
    await _record_event(
        signature,
        gift_type=gift_type,
        gift_name=gift_name,
        sender_id=sender_id,
        send_date=send_date,
        code=code,
        stars=stars,
        user_id=user_id,
        payload=owned,
    )
    logger.info("gift payment claimed via poll: code=%s user=%s gift=%s stars=%s", code, user_id, gift_name, stars)
    await send_message(
        user_id,
        f"✅ Платёж получен: {gift_name}\nЗачислено {stars} ⭐ на баланс Jackpot Casino.",
    )


async def poll_once(session: aiohttp.ClientSession) -> int:
    """Fetch owned gifts and process unseen ones. Returns count of new gifts."""
    offset = ""
    processed = 0
    for _ in range(MAX_PAGES_PER_POLL):
        result = await _get_user_gifts(session, offset)
        gifts = result.get("gifts") or []
        signatures = [owned_gift_signature(g) for g in gifts if isinstance(g, dict)]
        seen = await _seen_signatures(signatures)
        for gift in gifts:
            if not isinstance(gift, dict):
                continue
            signature = owned_gift_signature(gift)
            if signature in seen:
                continue
            await _process_owned_gift(gift)
            processed += 1
        offset = result.get("next_offset") or ""
        if not offset or not gifts:
            break
    return processed


async def run_gift_poller() -> None:
    if not BOT_TOKEN:
        logger.info("gift poller disabled: TELEGRAM_BOT_TOKEN is not set")
        return
    if not GIFT_ACCOUNT_ID:
        logger.info(
            "gift poller disabled: set GIFT_ACCOUNT_ID to the NetGram user id of @%s",
            GIFT_ACCOUNT_USERNAME,
        )
        return

    await init_db()
    logger.info(
        "gift poller started: account=@%s id=%s every %ss via %s",
        GIFT_ACCOUNT_USERNAME, GIFT_ACCOUNT_ID, GIFT_POLL_SECONDS, BOT_API_BASE,
    )
    async with aiohttp.ClientSession(timeout=REQUEST_TIMEOUT) as session:
        while True:
            try:
                count = await poll_once(session)
                if count:
                    logger.info("gift poll processed %s new gift(s)", count)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("gift poll failed")
            await asyncio.sleep(GIFT_POLL_SECONDS)
