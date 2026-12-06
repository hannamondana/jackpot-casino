"""Shared persistence helpers for wallet, bets and admin serialization."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Bet, User, utcnow


async def lock_user(session: AsyncSession, user_id: int) -> User | None:
    result = await session.execute(select(User).where(User.id == user_id).with_for_update())
    return result.scalar_one_or_none()


def credit(user: User, amount: int) -> None:
    """Plain balance credit. Used by deposits and admin grants."""
    if amount <= 0:
        return
    user.balance = int(user.balance) + int(amount)


def credit_winnings(user: User, amount: int) -> None:
    """Credit a game payout, track the max win and raise the wagering target."""
    if amount <= 0:
        return
    credit(user, amount)
    if int(amount) > int(user.max_win):
        user.max_win = int(amount)
    user.wager_required = int(user.wager_required or 0) + int(amount) * 10


def add_wager(user: User, amount: int) -> None:
    """A bet always counts toward wagering, win or lose."""
    if amount > 0:
        user.wager_current = int(user.wager_current or 0) + int(amount)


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
        "win_chance_mod": round(float(getattr(user, "win_chance_mod", 1.5) or 1.5), 1),
        "wager_required": int(user.wager_required or 0),
        "wager_current": int(user.wager_current or 0),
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
