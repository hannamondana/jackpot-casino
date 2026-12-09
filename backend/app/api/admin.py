"""Admin API. Access is restricted to Telegram IDs 87 and 332."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.dependencies import require_admin
from app.gift_market import _load_overrides, public_catalog, save_overrides
from app.models import AdminLog, User
from app.notify import send_message
from app.security import Identity
from app.services import admin_log, iso, user_payload

router = APIRouter(prefix="/api/admin", tags=["admin"])


class BalanceRequest(BaseModel):
    user_id: int = Field(gt=0)
    amount: int = Field(ne=0, ge=-100_000, le=100_000)


class BanRequest(BaseModel):
    user_id: int = Field(gt=0)
    banned: bool = True


class UserRef(BaseModel):
    user_id: int = Field(gt=0)


class WinChanceRequest(BaseModel):
    user_id: int = Field(gt=0)
    delta: float | None = Field(default=None, ge=-100, le=100)
    value: float | None = Field(default=None, ge=0, le=100)
    reset: bool = False


class AmountRequest(BaseModel):
    user_id: int = Field(gt=0)
    amount: int = Field(gt=0, le=100_000)


class BroadcastRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


class GiftPriceRequest(BaseModel):
    gift_name: str = Field(min_length=1, max_length=128)
    base_price: int | None = Field(default=None, ge=0, le=10_000_000)
    label: str | None = Field(default=None, max_length=128)
    art: str | None = Field(default=None, max_length=128)
    tier: str | None = Field(default=None, max_length=32)


@router.get("/me")
async def admin_me(identity: Identity = Depends(require_admin)) -> dict:
    return {"admin": True, "id": identity.id}


@router.get("/users")
async def admin_users(
    query: str | None = Query(default=None, max_length=64),
    limit: int = Query(default=50, ge=1, le=200),
    identity: Identity = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> dict:
    statement = select(User).order_by(User.created_at.desc()).limit(limit)
    if query:
        if query.isdigit():
            statement = statement.where(or_(User.id == int(query), User.username.ilike(f"%{query}%")))
        else:
            statement = statement.where(
                or_(User.username.ilike(f"%{query}%"), User.first_name.ilike(f"%{query}%"))
            )
    result = await session.execute(statement)
    users = result.scalars().all()
    return {
        "items": [
            {
                **user_payload(user, dev_mode=False),
                "created_at": iso(user.created_at),
            }
            for user in users
        ],
        "count": len(users),
    }


@router.post("/balance")
async def admin_balance(
    request: BalanceRequest,
    identity: Identity = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> dict:
    user = await session.get(User, request.user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Пользователь не найден")

    next_balance = int(user.balance) + request.amount
    if next_balance < 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Баланс не может быть отрицательным")
    user.balance = next_balance
    await session.commit()
    await session.refresh(user)
    return {"user": user_payload(user, dev_mode=False), "amount": request.amount, "by": identity.id}


@router.post("/ban")
async def admin_ban(
    request: BanRequest,
    identity: Identity = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> dict:
    user = await session.get(User, request.user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Пользователь не найден")
    if user.id in {87, 332} and request.banned:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Администратора нельзя забанить")
    user.is_banned = request.banned
    admin_log(
        session,
        identity.id,
        "ban" if request.banned else "unban",
        user.id,
        {"by": identity.id},
    )
    await session.commit()
    await session.refresh(user)
    return {"user": user_payload(user, dev_mode=False), "by": identity.id}


@router.post("/unban")
async def admin_unban(
    request: UserRef,
    identity: Identity = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> dict:
    return await admin_ban(BanRequest(user_id=request.user_id, banned=False), identity, session)


@router.post("/cooldown/reset")
async def admin_reset_cooldown(
    request: UserRef,
    identity: Identity = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> dict:
    user = await session.get(User, request.user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Пользователь не найден")
    user.case_cooldown_until = None
    admin_log(session, identity.id, "cooldown_reset", user.id, {"by": identity.id})
    await session.commit()
    return {"ok": True, "user_id": user.id, "by": identity.id}


@router.get("/winchance")
async def admin_get_winchance(
    user_id: int = Query(gt=0),
    identity: Identity = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> dict:
    user = await session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Пользователь не найден")
    return {"user_id": user.id, "win_chance_mod": round(float(user.win_chance_mod), 1)}


@router.post("/winchance")
async def admin_set_winchance(
    request: WinChanceRequest,
    identity: Identity = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> dict:
    user = await session.get(User, request.user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Пользователь не найден")

    current = float(user.win_chance_mod)
    if request.reset:
        updated = 1.5
    elif request.value is not None:
        updated = float(request.value)
    elif request.delta is not None:
        updated = current + float(request.delta)
    else:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Укажите delta, value или reset")

    updated = round(max(0.0, min(100.0, updated)), 1)
    user.win_chance_mod = updated
    admin_log(
        session,
        identity.id,
        "winchance",
        user.id,
        {"from": current, "to": updated, "by": identity.id},
    )
    await session.commit()
    await session.refresh(user)
    return {"user_id": user.id, "win_chance_mod": updated, "by": identity.id}


@router.post("/grant")
async def admin_grant(
    request: AmountRequest,
    identity: Identity = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> dict:
    user = await session.get(User, request.user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Пользователь не найден")
    user.balance = int(user.balance) + request.amount
    admin_log(session, identity.id, "grant", user.id, {"amount": request.amount, "by": identity.id})
    await session.commit()
    await session.refresh(user)
    return {"user": user_payload(user, dev_mode=False), "amount": request.amount, "by": identity.id}


@router.post("/take")
async def admin_take(
    request: AmountRequest,
    identity: Identity = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> dict:
    user = await session.get(User, request.user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Пользователь не найден")
    if int(user.balance) < request.amount:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Недостаточно звёзд на балансе")
    user.balance = int(user.balance) - request.amount
    admin_log(session, identity.id, "take", user.id, {"amount": request.amount, "by": identity.id})
    await session.commit()
    await session.refresh(user)
    return {"user": user_payload(user, dev_mode=False), "amount": request.amount, "by": identity.id}


@router.post("/broadcast")
async def admin_broadcast(
    request: BroadcastRequest,
    identity: Identity = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> dict:
    import asyncio

    result = await session.execute(select(User.id))
    user_ids = [int(row[0]) for row in result.all()]

    semaphore = asyncio.Semaphore(10)

    async def deliver(chat_id: int) -> bool:
        async with semaphore:
            return await send_message(chat_id, request.message)

    delivered = await asyncio.gather(*(deliver(uid) for uid in user_ids))
    sent = sum(1 for ok in delivered if ok)
    admin_log(
        session,
        identity.id,
        "broadcast",
        None,
        {"sent": sent, "total": len(user_ids), "message": request.message, "by": identity.id},
    )
    await session.commit()
    logging.getLogger("jackpotcasino.admin").info("broadcast by %s sent=%s total=%s", identity.id, sent, len(user_ids))
    return {"sent": sent, "total": len(user_ids), "by": identity.id}


@router.get("/gift-prices")
async def admin_gift_prices(identity: Identity = Depends(require_admin)) -> dict:
    return {"items": public_catalog(), "overrides": _load_overrides()}


@router.post("/gift-prices")
async def admin_update_gift_price(
    request: GiftPriceRequest,
    identity: Identity = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> dict:
    overrides = _load_overrides()
    overrides[request.gift_name] = {
        key: value
        for key, value in {
            "base_price": request.base_price,
            "label": request.label,
            "art": request.art,
            "tier": request.tier,
        }.items()
        if value is not None
    }
    save_overrides(overrides)
    admin_log(session, identity.id, "gift_price", None, {"gift_name": request.gift_name, "override": overrides[request.gift_name]})
    await session.commit()
    return {"ok": True, "gift_name": request.gift_name, "override": overrides[request.gift_name]}


@router.get("/logs")
async def admin_logs(
    limit: int = Query(default=50, ge=1, le=200),
    identity: Identity = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> dict:
    result = await session.execute(select(AdminLog).order_by(AdminLog.created_at.desc()).limit(limit))
    rows = result.scalars().all()
    return {
        "items": [
            {
                "id": row.id,
                "admin_id": row.admin_id,
                "action": row.action,
                "target_id": row.target_id,
                "detail": row.detail,
                "created_at": iso(row.created_at),
            }
            for row in rows
        ]
    }
