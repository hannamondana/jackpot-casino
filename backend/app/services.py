"""Shared persistence helpers for wallet, bets and admin serialization."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import case, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Bet, TransactionLog, User, UserInventory, utcnow


async def lock_user(session: AsyncSession, user_id: int) -> User | None:
    result = await session.execute(select(User).where(User.id == user_id).with_for_update())
    return result.scalar_one_or_none()


async def try_debit(session: AsyncSession, user_id: int, amount: int) -> bool:
    """Atomically subtract `amount` when the balance covers it.

    The conditional UPDATE is the single source of truth for the funds check,
    so two concurrent bets cannot both pass a stale balance read and spend the
    same stars twice (double-spend dupe). Returns False when funds are short.
    """
    if amount <= 0:
        return True
    result = await session.execute(
        update(User)
        .where(User.id == user_id, User.balance >= amount)
        .values(balance=User.balance - amount)
    )
    return result.rowcount > 0


async def credit_winnings_atomic(session: AsyncSession, user_id: int, amount: int) -> None:
    """Atomically credit a payout and track the personal max win."""
    if amount <= 0:
        return
    await session.execute(
        update(User)
        .where(User.id == user_id)
        .values(
            balance=User.balance + amount,
            max_win=case((User.max_win < amount, amount), else_=User.max_win),
        )
    )


def credit(user: User, amount: int) -> None:
    """Plain balance credit. Used by deposits and admin grants."""
    if amount <= 0:
        return
    user.balance = int(user.balance) + int(amount)


def credit_winnings(user: User, amount: int) -> None:
    """Credit a game payout and track the personal max win."""
    if amount <= 0:
        return
    credit(user, amount)
    if int(amount) > int(user.max_win):
        user.max_win = int(amount)


def debit(user: User, amount: int) -> None:
    user.balance = int(user.balance) - int(amount)


def record_bet(
    session: AsyncSession,
    user_id: int,
    game: str,
    wager: int,
    multiplier: float,
    payout: int,
    prize: str | None = None,
    detail: dict[str, Any] | None = None,
) -> Bet:
    bet = Bet(
        user_id=user_id,
        game=game,
        wager=int(wager),
        multiplier=round(float(multiplier), 4),
        payout=int(payout),
        prize=prize,
        detail=detail,
    )
    session.add(bet)
    return bet


def iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    return value.replace(microsecond=0).isoformat() + "Z"


def admin_log(
    session: AsyncSession,
    admin_id: int,
    action: str,
    target_id: int | None = None,
    detail: dict[str, Any] | None = None,
) -> "AdminLog":
    from app.models import AdminLog

    entry = AdminLog(admin_id=admin_id, action=action, target_id=target_id, detail=detail)
    session.add(entry)
    return entry


def user_payload(user: User, *, dev_mode: bool) -> dict[str, Any]:
    return {
        "id": user.id,
        "username": user.username,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "photo_url": user.photo_url,
        "balance": int(user.balance),
        "max_win": int(user.max_win),
        "win_chance_mod": round(float(1.5 if getattr(user, "win_chance_mod", None) is None else user.win_chance_mod), 1),
        "is_banned": bool(user.is_banned),
        "referred_by": user.referred_by,
        "cooldown_until": iso(user.case_cooldown_until),
        "dev_mode": dev_mode,
    }


async def user_stats(session: AsyncSession, user_id: int) -> dict[str, int]:
    result = await session.execute(
        select(
            func.count(Bet.id),
            func.coalesce(func.sum(Bet.wager), 0),
            func.coalesce(func.sum(Bet.payout), 0),
        ).where(Bet.user_id == user_id, Bet.game != "deposit")
    )
    rounds, wagered, won = result.one()
    return {
        "rounds": int(rounds or 0),
        "wagered": int(wagered or 0),
        "won": int(won or 0),
    }


def cooldown_seconds(user: User) -> int:
    if user.case_cooldown_until is None:
        return 0
    delta = (user.case_cooldown_until - utcnow()).total_seconds()
    return max(0, int(delta + 0.999))


def log_transaction(
    session: AsyncSession,
    user_id: int,
    type_: str,
    amount: int = 0,
    *,
    gift_name: str | None = None,
    ref_id: str | None = None,
    detail: dict[str, Any] | None = None,
) -> TransactionLog:
    entry = TransactionLog(
        user_id=user_id,
        type=type_,
        amount=int(amount),
        gift_name=gift_name,
        ref_id=ref_id,
        detail=detail,
    )
    session.add(entry)
    return entry


def add_inventory_item(
    session: AsyncSession,
    user_id: int,
    *,
    gift_name: str,
    label: str,
    art: str,
    tier: str,
    value: int,
    source: str | None = None,
    attributes: dict[str, Any] | None = None,
) -> UserInventory:
    item = UserInventory(
        user_id=user_id,
        gift_name=gift_name,
        label=label,
        art=art,
        tier=tier,
        value=int(value),
        status="owned",
        source=source,
        attributes=attributes,
    )
    session.add(item)
    return item


def inventory_payload(item: UserInventory) -> dict[str, Any]:
    return {
        "id": item.id,
        "gift_name": item.gift_name,
        "label": item.label,
        "art": item.art,
        "tier": item.tier,
        "value": int(item.value),
        "status": item.status,
        "source": item.source,
        "attributes": item.attributes or {},
        "created_at": iso(item.created_at),
        "sold_at": iso(item.sold_at),
        "withdrawn_at": iso(item.withdrawn_at),
    }
