"""Player profile, history and deposit logic."""

from __future__ import annotations

import logging
import uuid

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import MAX_DEPOSIT, MIN_DEPOSIT, PRODUCTION
from app.database import get_session
from app.dependencies import ensure_not_banned, get_current_user
from app.models import Bet, User, Withdrawal
from app.notify import notify_admins, send_stars_invoice
from app.services import iso, try_debit, user_payload, user_stats

router = APIRouter(prefix="/api", tags=["player"])
logger = logging.getLogger("jackpotcasino.wallet")


class DepositRequest(BaseModel):
    amount: int = Field(ge=MIN_DEPOSIT, le=MAX_DEPOSIT)


class WithdrawRequest(BaseModel):
    amount: int = Field(ge=2500, le=100_000)


@router.get("/me")
async def me(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    stats = await user_stats(session, user.id)
    payload = user_payload(user, dev_mode=not PRODUCTION)
    payload["stats"] = stats
    return payload


@router.get("/history")
async def history(
    limit: int = Query(default=50, ge=1, le=100),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    result = await session.execute(
        select(Bet).where(Bet.user_id == user.id).order_by(Bet.created_at.desc(), Bet.id.desc()).limit(limit)
    )
    rows = result.scalars().all()
    return {
        "items": [
            {
                "id": bet.id,
                "game": bet.game,
                "wager": int(bet.wager),
                "multiplier": float(bet.multiplier),
                "payout": int(bet.payout),
                "prize": bet.prize,
                "created_at": iso(bet.created_at),
            }
            for bet in rows
        ],
        "count": len(rows),
    }


@router.post("/wallet/deposit")
async def create_deposit_invoice(
    request: DepositRequest,
    user: User = Depends(get_current_user),
) -> dict:
    ensure_not_banned(user)
    if request.amount < MIN_DEPOSIT:
        raise HTTPException(400, f"Минимальное пополнение — {MIN_DEPOSIT} звёзд")

    payload = f"deposit_{user.id}_{request.amount}_{uuid.uuid4().hex[:8]}"
    
    try:
        await send_stars_invoice(user.id, request.amount, payload)
    except Exception as error:
        raise HTTPException(502, "Не удалось создать счёт Telegram Stars") from error

    return {
        "status": "invoice_sent",
        "amount": request.amount,
        "currency": "XTR",
    }


@router.post("/wallet/withdraw")
async def request_withdrawal(
    request: WithdrawRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    ensure_not_banned(user)
    amount = int(request.amount)

    if not await try_debit(session, user.id, amount):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Недостаточно звёзд для вывода")
    await session.refresh(user)

    withdrawal = Withdrawal(user_id=user.id, amount=amount, status="pending")
    session.add(withdrawal)
    await session.flush()
    withdrawal_id = withdrawal.id
    await session.commit()
    await session.refresh(user)

    username = user.username or ""
    profile_url = f"https://t.me/{username}" if username else f"tg://user?id={user.id}"
    display = username or f"id{user.id}"
    text = (
        f"ПОСТУПИЛ ЗАПРОС НА ВЫПЛАТУ ОТ @{display}\n"
        f"СУММА: {amount / 1000:.1f}K звезд"
    )
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Написать в ЛС", url=profile_url),
                InlineKeyboardButton(text="Выплачено", callback_data=f"wd_paid:{withdrawal_id}"),
            ]
        ]
    )
    notified = await notify_admins(text, keyboard)
    logger.info("withdrawal #%s user=%s amount=%s notified=%s", withdrawal_id, user.id, amount, notified)

    return {
        "ok": True,
        "withdrawal_id": withdrawal_id,
        "amount": amount,
        "status": "pending",
        "balance": int(user.balance),
        "notified": notified,
    }
