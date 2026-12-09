"""NFT inventory, gift payments and market catalogue endpoints."""

from __future__ import annotations

import secrets
import string
from datetime import timedelta
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import GIFT_ACCOUNT_USERNAME
from app.database import get_session
from app.dependencies import ensure_not_banned, get_current_user
from app.gift_market import public_catalog
from app.models import PaymentCode, User, UserInventory, utcnow
from app.notify import notify_admins
from app.services import credit, inventory_payload, log_transaction

router = APIRouter(prefix="/api", tags=["inventory"])

CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
PAYMENT_CODE_TTL = timedelta(hours=24)
MAX_PENDING_CODES = 5


class SellRequest(BaseModel):
    item_ids: list[int] | None = None


class WithdrawInventoryRequest(BaseModel):
    item_ids: list[int] | None = None


def _new_code() -> str:
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(4))


async def _expire_payment_codes(session: AsyncSession, user_id: int) -> None:
    cutoff = utcnow() - PAYMENT_CODE_TTL
    stale = await session.execute(
        select(PaymentCode).where(
            PaymentCode.user_id == user_id,
            PaymentCode.status == "pending",
            PaymentCode.created_at < cutoff,
        )
    )
    for code in stale.scalars().all():
        code.status = "expired"


@router.get("/inventory")
async def list_inventory(
    status_filter: str | None = Query(default="owned", alias="status"),
    limit: int = Query(default=100, ge=1, le=500),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    statement = select(UserInventory).where(UserInventory.user_id == user.id)
    if status_filter and status_filter != "all":
        statement = statement.where(UserInventory.status == status_filter)
    statement = statement.order_by(UserInventory.created_at.desc(), UserInventory.id.desc()).limit(limit)
    result = await session.execute(statement)
    items = result.scalars().all()
    return {
        "items": [inventory_payload(item) for item in items],
        "count": len(items),
        "total_value": sum(int(item.value) for item in items if item.status == "owned"),
    }


@router.post("/inventory/sell")
async def sell_inventory(
    request: SellRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    ensure_not_banned(user)
    statement = select(UserInventory).where(UserInventory.user_id == user.id, UserInventory.status == "owned")
    if request.item_ids:
        statement = statement.where(UserInventory.id.in_(request.item_ids))
    result = await session.execute(statement)
    items = result.scalars().all()
    if not items:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Нет подарков для продажи")

    total = sum(int(item.value) for item in items)
    for item in items:
        item.status = "sold"
        item.sold_at = utcnow()
    credit(user, total)
    log_transaction(
        session,
        user.id,
        "sell_gift",
        total,
        ref_id="inventory",
        detail={"item_ids": [item.id for item in items], "count": len(items)},
    )
    await session.commit()
    await session.refresh(user)
    return {
        "ok": True,
        "sold": len(items),
        "total": total,
        "balance": int(user.balance),
    }


@router.post("/inventory/withdraw")
async def withdraw_inventory(
    request: WithdrawInventoryRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    ensure_not_banned(user)
    statement = select(UserInventory).where(UserInventory.user_id == user.id, UserInventory.status == "owned")
    if request.item_ids:
        statement = statement.where(UserInventory.id.in_(request.item_ids))
    result = await session.execute(statement)
    items = result.scalars().all()
    if not items:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Нет подарков для вывода")

    total = sum(int(item.value) for item in items)
    for item in items:
        item.status = "withdrawal_pending"
        item.withdrawn_at = utcnow()
    log_transaction(
        session,
        user.id,
        "inventory_withdraw",
        total,
        ref_id="inventory",
        detail={
            "item_ids": [item.id for item in items],
            "count": len(items),
            "items": [{"id": item.id, "gift_name": item.gift_name, "value": item.value} for item in items],
        },
    )
    await session.commit()

    username = user.username or ""
    profile_url = f"https://t.me/{username}" if username else f"tg://user?id={user.id}"
    display = username or f"id{user.id}"
    preview = ", ".join(item.gift_name for item in items[:8])
    if len(items) > 8:
        preview += f" и ещё {len(items) - 8}"
    notified = await notify_admins(
        f"ЗАПРОС НА ВЫВОД NFT ОТ @{display}\nПОДАРКОВ: {len(items)}\nСУММА ПО КАТАЛОГУ: {total} ⭐\n{preview}\n{profile_url}"
    )
    return {
        "ok": True,
        "withdrawal_pending": len(items),
        "total_value": total,
        "notified": notified,
    }


@router.post("/wallet/deposit/gift")
async def create_gift_payment_code(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    ensure_not_banned(user)
    await _expire_payment_codes(session, user.id)

    pending = await session.execute(
        select(PaymentCode).where(PaymentCode.user_id == user.id, PaymentCode.status == "pending")
    )
    pending_codes = pending.scalars().all()
    if len(pending_codes) >= MAX_PENDING_CODES:
        oldest = min(pending_codes, key=lambda item: item.created_at)
        oldest.status = "expired"

    for _ in range(10):
        code = _new_code()
        exists = await session.execute(select(PaymentCode).where(PaymentCode.code == code))
        if exists.scalar_one_or_none() is None:
            break
    else:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Не удалось сгенерировать код")

    payment = PaymentCode(code=code, user_id=user.id, status="pending")
    session.add(payment)
    await session.commit()

    bot = f"@{GIFT_ACCOUNT_USERNAME.lstrip('@')}"
    return {
        "ok": True,
        "code": code,
        "comment": f"#{code}",
        "bot": bot,
        "instructions": [
            f"1. Напишите {bot} и передайте NFT-подарок.",
            f"2. В комментарии к подарку укажите {code} (например #{code}).",
            "3. Дождитесь ✅ от бота.",
            "4. Перезайдите в приложение — звёзды уже на балансе.",
        ],
        "expires_in_hours": 24,
    }


@router.get("/gifts/prices")
async def gift_prices() -> dict[str, Any]:
    return {
        "source": "netgram_market_baseline",
        "items": public_catalog(),
    }
