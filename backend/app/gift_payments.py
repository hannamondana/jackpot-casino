"""Shared NFT gift payment logic: payload parsing, pricing and claiming.

Used by the bot handler (gifts sent directly to the bot chat) and by the
gift-account poller (gifts owned by the @jackpotcas user account, fetched via
the NetGram Bot API ``getUserGifts`` method).
"""

from __future__ import annotations

import re
from typing import Any

from sqlalchemy import select, update

from app.database import SessionLocal
from app.gift_market import attributes_from_unique_gift, normalize_gift_name, price_for_gift
from app.models import PaymentCode, User, utcnow
from app.services import log_transaction

PAYMENT_CODE_RE = re.compile(r"#\s*([A-Z0-9]{4})", re.IGNORECASE)


def _d(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def find_payment_code(*texts: Any) -> str | None:
    for text in texts:
        if not text:
            continue
        match = PAYMENT_CODE_RE.search(str(text))
        if match:
            return match.group(1).upper()
    return None


def describe_gift_payload(payload: dict[str, Any]) -> dict[str, Any] | None:
    """Normalize a ``gift``/``unique_gift`` service payload into name+price data.

    Accepts both Bot API message fields (``{"gift": {...}}`` /
    ``{"unique_gift": {...}}``) and ``getUserGifts`` owned-gift entries after
    they are wrapped into the same shape.
    """
    if payload.get("unique_gift"):
        info = _d(payload["unique_gift"])
        gift = _d(info.get("gift"))
        name = normalize_gift_name(gift.get("base_name") or gift.get("name") or "") or "Unique Gift"
        attributes = attributes_from_unique_gift(gift)
        floor = int(info.get("last_resale_star_count") or 0)
        extra = {
            "gift_id": gift.get("gift_id"),
            "unique_name": gift.get("name"),
            "number": gift.get("number"),
            "model": _d(gift.get("model")).get("name"),
            "symbol": _d(gift.get("symbol")).get("name"),
            "backdrop": _d(gift.get("backdrop")).get("name"),
        }
    elif payload.get("gift"):
        info = _d(payload["gift"])
        gift = _d(info.get("gift"))
        sticker = _d(gift.get("sticker"))
        raw_name = None
        for candidate in (
            gift.get("id"),
            sticker.get("emoji"),
            sticker.get("custom_emoji_id"),
            sticker.get("file_unique_id"),
        ):
            if candidate and not str(candidate).isdigit():
                raw_name = str(candidate)
                break
        name = normalize_gift_name(raw_name) or "Gift"
        attributes = []
        floor = int(gift.get("star_count") or 0)
        extra = {
            "gift_id": gift.get("id"),
            "emoji": sticker.get("emoji"),
            "star_count": floor,
        }
    else:
        return None

    priced = price_for_gift(name, attributes)
    price = max(int(priced["price"]), floor, 1)
    priced["price"] = price
    priced["floor"] = floor
    return {
        "name": str(priced["name"]),
        "attributes": attributes,
        "priced": priced,
        "comment": info.get("text"),
        "extra": {key: value for key, value in extra.items() if value is not None},
    }


async def claim_gift_payment(
    *,
    code: str,
    gift_name: str,
    attributes: list[dict[str, Any]],
    priced: dict[str, Any],
    extra: dict[str, Any],
    stars: int,
    sender_id: int | None,
    message_id: int | None,
) -> tuple[int, int] | None:
    """Mark the payment code used and credit stars. Returns (user_id, stars)."""
    async with SessionLocal() as db:
        result = await db.execute(
            select(PaymentCode).where(PaymentCode.code == code, PaymentCode.status == "pending")
        )
        payment = result.scalar_one_or_none()
        if payment is None:
            return None

        payment.status = "claimed"
        payment.gift_name = gift_name
        payment.attributes = {"items": attributes, "priced": priced, "gift": extra}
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
            detail={"sender_id": sender_id, "message_id": message_id, "priced": priced, "gift": extra},
        )
        await db.commit()
        return payment.user_id, stars


def owned_gift_signature(owned: dict[str, Any]) -> str:
    """Stable dedup key for a gift owned by the payment account."""
    import hashlib
    import json

    gift = _d(owned.get("gift"))
    gift_key = (
        owned.get("owned_gift_id")
        or gift.get("gift_id")
        or gift.get("id")
        or gift.get("name")
        or ""
    )
    sender = _d(owned.get("sender_user")).get("id")
    raw = "|".join(
        str(part)
        for part in (
            owned.get("type"),
            gift_key,
            gift.get("number"),
            sender,
            owned.get("send_date"),
        )
    )
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def owned_gift_payload(owned: dict[str, Any]) -> dict[str, Any] | None:
    """Wrap a ``getUserGifts`` entry into the shape ``describe_gift_payload`` expects."""
    gift_type = owned.get("type")
    gift = _d(owned.get("gift"))
    if not gift:
        return None
    if gift_type == "unique":
        return {"unique_gift": {"gift": gift, "text": owned.get("text")}}
    if gift_type == "regular":
        return {"gift": {"gift": gift, "text": owned.get("text")}}
    # Fallback: guess by presence of unique-gift fields.
    if "base_name" in gift or "number" in gift:
        return {"unique_gift": {"gift": gift, "text": owned.get("text")}}
    return {"gift": {"gift": gift, "text": owned.get("text")}}
