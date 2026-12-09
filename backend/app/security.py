"""Telegram WebApp initData verification and request identity."""

from __future__ import annotations

import hashlib
import hmac
import json
import time
import urllib.parse
from dataclasses import dataclass
from typing import Any

from fastapi import HTTPException, Request, status

from app.config import BOT_TOKEN, DEV_BYPASS_TOKEN, INIT_DATA_TTL, is_dev_bypass_enabled
from app.config import PRODUCTION


@dataclass(frozen=True)
class Identity:
    id: int
    first_name: str | None = None
    last_name: str | None = None
    username: str | None = None
    photo_url: str | None = None
    language_code: str | None = None
    via: str = "telegram"


def validate_init_data(raw_init_data: str, bot_token: str, ttl: int = INIT_DATA_TTL) -> dict[str, Any]:
    """Validate Telegram WebApp initData; raises 401 on any mismatch."""
    if not bot_token:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="BOT_TOKEN не настроен")
    if not raw_init_data:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Нет initData")

    try:
        pairs = urllib.parse.parse_qsl(raw_init_data, keep_blank_values=True, strict_parsing=False)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Некорректный initData") from error

    received_hash = None
    data_pairs: list[tuple[str, str]] = []
    for key, value in pairs:
        if key == "hash":
            received_hash = value
        else:
            data_pairs.append((key, value))

    if not received_hash:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Подпись initData отсутствует")

    data_pairs.sort(key=lambda item: item[0])
    data_check_string = "\n".join(f"{key}={value}" for key, value in data_pairs)
    secret_key = hmac.new(b"WebAppData", bot_token.encode("utf-8"), hashlib.sha256).digest()
    calculated = hmac.new(secret_key, data_check_string.encode("utf-8"), hashlib.sha256).hexdigest()

    if not hmac.compare_digest(calculated, received_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Подпись initData неверна")

    payload = dict(data_pairs)
    try:
        auth_date = int(payload.get("auth_date", "0"))
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Некорректный auth_date") from error

    now = int(time.time())
    if auth_date <= 0 or now - auth_date > ttl:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="initData просрочен")
    if auth_date > now + 60:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="initData из будущего")

    try:
        user = json.loads(payload.get("user", "{}"))
    except json.JSONDecodeError as error:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Некорректный user в initData") from error

    if not isinstance(user, dict) or not isinstance(user.get("id"), int):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="initData без user.id")

    payload["_user"] = user
    return payload


def validate_widget_auth(raw_payload: str, bot_token: str, ttl: int = INIT_DATA_TTL) -> dict[str, Any]:
    """Validate NetGram/Telegram Login Widget payload.

    Widget signature: HMAC_SHA256(key=SHA256(bot_token), data_check_string),
    where data_check_string is every field except ``hash`` sorted by key as
    ``key=value`` lines joined by ``\\n``.
    """
    if not bot_token:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="BOT_TOKEN не настроен")
    if not raw_payload:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Нет данных виджета")

    try:
        payload = json.loads(raw_payload)
    except json.JSONDecodeError as error:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Некорректный JSON виджета") from error
    if not isinstance(payload, dict):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Некорректный payload виджета")

    received_hash = payload.get("hash")
    if not isinstance(received_hash, str) or len(received_hash) != 64:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Подпись виджета отсутствует")

    fields = {
        str(key): "" if value is None else str(value)
        for key, value in payload.items()
        if key != "hash"
    }
    if any("\n" in value or "\r" in value for value in fields.values()):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Недопустимые символы в данных виджета")

    data_check_string = "\n".join(f"{key}={fields[key]}" for key in sorted(fields))
    secret_key = hashlib.sha256(bot_token.encode("utf-8")).digest()
    calculated = hmac.new(secret_key, data_check_string.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(calculated, received_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Подпись виджета неверна")

    try:
        auth_date = int(fields.get("auth_date", "0"))
        user_id = int(fields.get("id", "0"))
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Некорректные поля виджета") from error

    now = int(time.time())
    if auth_date <= 0 or now - auth_date > ttl or auth_date > now + 60:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Данные виджета просрочены")
    if user_id <= 0:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Виджет без user.id")

    payload["_user"] = {
        "id": user_id,
        "first_name": fields.get("first_name"),
        "last_name": fields.get("last_name"),
        "username": fields.get("username"),
        "photo_url": fields.get("photo_url"),
        "language_code": fields.get("language_code"),
    }
    return payload


async def get_identity(request: Request) -> Identity:
    """Resolve identity from dev bypass, NetGram widget or signed initData."""
    dev_token = request.headers.get("x-dev-token", "")
    # Dev bypass is for direct local hits only: anything proxied (Caddy adds
    # X-Forwarded-For) must authenticate with real Telegram initData.
    via_proxy = bool(request.headers.get("x-forwarded-for"))
    if is_dev_bypass_enabled() and not via_proxy and dev_token and hmac.compare_digest(dev_token, DEV_BYPASS_TOKEN):
        raw_id = request.headers.get("x-dev-user-id", "1")
        try:
            user_id = int(raw_id)
        except ValueError as error:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Некорректный X-Dev-User-Id") from error
        return Identity(
            id=user_id,
            first_name="Dev Player",
            username="dev_player",
            via="dev",
        )

    if PRODUCTION and dev_token:
        # Explicitly ignored on production builds; fall through to widget/initData.
        pass

    raw_widget = request.headers.get("x-netgram-auth", "")
    if raw_widget:
        payload = validate_widget_auth(raw_widget, BOT_TOKEN)
        user = payload["_user"]
        return Identity(
            id=int(user["id"]),
            first_name=user.get("first_name"),
            last_name=user.get("last_name"),
            username=user.get("username"),
            photo_url=user.get("photo_url"),
            language_code=user.get("language_code"),
            via="netgram",
        )

    raw_init_data = request.headers.get("x-telegram-init-data", "")
    payload = validate_init_data(raw_init_data, BOT_TOKEN)
    user = payload["_user"]
    return Identity(
        id=int(user["id"]),
        first_name=user.get("first_name"),
        last_name=user.get("last_name"),
        username=user.get("username"),
        photo_url=user.get("photo_url"),
        language_code=user.get("language_code"),
        via="telegram",
    )
