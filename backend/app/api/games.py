"""Server-authoritative game endpoints for JACKPOT CASINO.

Wallet flow: debit on round start, credit on settlement. Outcomes (case prize,
mines layout, crash point, plinko path, slot reels) are generated here only.
"""

from __future__ import annotations

import logging
import math
import secrets
import threading
import time
import uuid
from datetime import timedelta
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import (
    CASE_COOLDOWN_SECONDS,
    CASES_ENABLED,
    CRASH_EDGE,
    CRASH_GROWTH,
    CRASH_MAX,
    CRASH_ROUND_TTL,
    MAX_BET,
    MINE_ROUND_TTL,
    PRODUCTION,
    UPGRADE_ENABLED,
)
from app.database import get_session
from app.dependencies import ensure_not_banned, get_current_user
from app.models import Bet, User, utcnow
from app.services import add_wager, cooldown_seconds, credit_winnings, debit, lock_user, record_bet

router = APIRouter(prefix="/api/games", tags=["games"])
logger = logging.getLogger("jackpot.games")

WIN_CHANCE = 0.005
RESTRICTED_IDS = {1, 2, 3}
MINES_SAFE_CHANCE = 0.2
MINES_SAFE_CHANCE_RESTRICTED = 0.01

_lock = threading.Lock()
_crash_rounds: dict[str, dict[str, Any]] = {}
_mines_rounds: dict[str, dict[str, Any]] = {}

# ---------------------------------------------------------------------------
# Catalogue вЂ” mirrors src/frontend/src/lib/cases.js
# ---------------------------------------------------------------------------

CASES: dict[str, dict[str, Any]] = {
    "bear-ring": {
        "name": "Мишка и Кольцо",
        "price": 160,
        "cover": "bunny-anim-d6GrZl2p",
        "prizes": [
            {"name": "bunny-anim-d6GrZl2p", "label": "Мишка", "art": "bunny-anim-d6GrZl2p", "tier": "rare", "value": 60, "weight": 70},
            {"name": "diamonds-animation-H5_uiRtF", "label": "Алмаз", "art": "diamonds-animation-H5_uiRtF", "tier": "legendary", "value": 380, "weight": 30},
        ],
    },
    "heart-diamond": {
        "name": "Сердце и Алмаз",
        "price": 160,
        "cover": "telegram-gift-sticker-5-BAGAiB2D",
        "prizes": [
            {"name": "telegram-gift-sticker-5-BAGAiB2D", "label": "Сердце", "art": "telegram-gift-sticker-5-BAGAiB2D", "tier": "epic", "value": 70, "weight": 75},
            {"name": "diamonds-animation-H5_uiRtF", "label": "Алмаз", "art": "diamonds-animation-H5_uiRtF", "tier": "legendary", "value": 380, "weight": 25},
        ],
    },
    "bear-cup": {
        "name": "Мишка и Кубок",
        "price": 180,
        "cover": "bunny-anim-d6GrZl2p",
        "prizes": [
            {"name": "bunny-anim-d6GrZl2p", "label": "Мишка", "art": "bunny-anim-d6GrZl2p", "tier": "rare", "value": 60, "weight": 75},
            {"name": "arena-gift-COM6Xf24", "label": "Кубок", "art": "arena-gift-COM6Xf24", "tier": "epic", "value": 500, "weight": 25},
        ],
    },
    "virus-outbreak": {
        "name": "Virus Outbreak",
        "price": 250,
        "cover": "virus-box-DcR_E7bm",
        "prizes": [
            {"name": "virus-good-K0khb3sp", "label": "Антивирус", "art": "virus-good-K0khb3sp", "tier": "rare", "value": 40, "weight": 30},
            {"name": "minecraft-block-CiRkSOs6", "label": "Блок", "art": "minecraft-block-CiRkSOs6", "tier": "common", "value": 80, "weight": 22},
            {"name": "snake-box", "label": "Змеиный бокс", "art": "snake-box", "tier": "rare", "value": 140, "weight": 18},
            {"name": "telegram-gift-sticker-1-B0bPyv5m", "label": "Стикер I", "art": "telegram-gift-sticker-1-B0bPyv5m", "tier": "common", "value": 200, "weight": 12},
            {"name": "pepe-karate-CBS7k17P", "label": "Pepe Karate", "art": "pepe-karate-CBS7k17P", "tier": "rare", "value": 320, "weight": 9},
            {"name": "virus-box-DcR_E7bm", "label": "Вирус-бокс", "art": "virus-box-DcR_E7bm", "tier": "epic", "value": 600, "weight": 5},
            {"name": "virus-spin-DX6nhKtj", "label": "Вирус-спин", "art": "virus-spin-DX6nhKtj", "tier": "epic", "value": 1200, "weight": 3},
            {"name": "arena-gift-COM6Xf24", "label": "Кубок", "art": "arena-gift-COM6Xf24", "tier": "epic", "value": 4000, "weight": 1},
        ],
    },
    "minecraft-cave": {
        "name": "Minecraft Cave",
        "price": 300,
        "cover": "minecraft-block-CiRkSOs6",
        "prizes": [
            {"name": "minecraft-block-CiRkSOs6", "label": "Блок", "art": "minecraft-block-CiRkSOs6", "tier": "common", "value": 50, "weight": 35},
            {"name": "InstantRamen", "label": "Рамен", "art": "InstantRamen", "tier": "common", "value": 100, "weight": 25},
            {"name": "snake-box", "label": "Змеиный бокс", "art": "snake-box", "tier": "rare", "value": 160, "weight": 15},
            {"name": "virus-box-DcR_E7bm", "label": "Вирус-бокс", "art": "virus-box-DcR_E7bm", "tier": "epic", "value": 280, "weight": 10},
            {"name": "pepe-karate-CBS7k17P", "label": "Pepe Karate", "art": "pepe-karate-CBS7k17P", "tier": "rare", "value": 450, "weight": 8},
            {"name": "slot-machine-sticker-h-Hzp_eD", "label": "Слот-машина", "art": "slot-machine-sticker-h-Hzp_eD", "tier": "legendary", "value": 1000, "weight": 4},
            {"name": "diamonds-animation-H5_uiRtF", "label": "Алмаз", "art": "diamonds-animation-H5_uiRtF", "tier": "legendary", "value": 2500, "weight": 2},
            {"name": "arena-gift-COM6Xf24", "label": "Кубок", "art": "arena-gift-COM6Xf24", "tier": "epic", "value": 7000, "weight": 1},
        ],
    },
    "telegram-gifts": {
        "name": "Telegram Gifts",
        "price": 500,
        "cover": "telegram-gift-sticker-14-DkPuZ38B",
        "prizes": [
            {"name": "telegram-gift-sticker-1-B0bPyv5m", "label": "Стикер I", "art": "telegram-gift-sticker-1-B0bPyv5m", "tier": "common", "value": 55, "weight": 30},
            {"name": "telegram-gift-sticker-5-BAGAiB2D", "label": "Сердце", "art": "telegram-gift-sticker-5-BAGAiB2D", "tier": "epic", "value": 100, "weight": 22},
            {"name": "telegram-gift-sticker-14-DkPuZ38B", "label": "Pepe-стикер", "art": "telegram-gift-sticker-14-DkPuZ38B", "tier": "rare", "value": 180, "weight": 18},
            {"name": "InstantRamen", "label": "Рамен", "art": "InstantRamen", "tier": "common", "value": 320, "weight": 12},
            {"name": "peach-animation-DiUY_FhD", "label": "Персик", "art": "peach-animation-DiUY_FhD", "tier": "rare", "value": 560, "weight": 8},
            {"name": "gold-frog-animation-DXkno6KH", "label": "Золотая жаба", "art": "gold-frog-animation-DXkno6KH", "tier": "legendary", "value": 1200, "weight": 5},
            {"name": "pepe-gift-BWF9pZUK", "label": "Pepe Gift", "art": "pepe-gift-BWF9pZUK", "tier": "epic", "value": 2200, "weight": 3},
            {"name": "slot-machine-sticker-h-Hzp_eD", "label": "Слот-машина", "art": "slot-machine-sticker-h-Hzp_eD", "tier": "legendary", "value": 5000, "weight": 1.5},
            {"name": "diamonds-animation-H5_uiRtF", "label": "Алмаз", "art": "diamonds-animation-H5_uiRtF", "tier": "legendary", "value": 11000, "weight": 0.5},
        ],
    },
    "diamond-vault": {
        "name": "Diamond Vault",
        "price": 1000,
        "cover": "diamonds-animation-H5_uiRtF",
        "prizes": [
            {"name": "star-CoPB0XrJ", "label": "Звезда", "art": "star-CoPB0XrJ", "tier": "rare", "value": 50, "weight": 28},
            {"name": "peach-animation-DiUY_FhD", "label": "Персик", "art": "peach-animation-DiUY_FhD", "tier": "rare", "value": 120, "weight": 22},
            {"name": "bunny-anim-d6GrZl2p", "label": "Мишка", "art": "bunny-anim-d6GrZl2p", "tier": "rare", "value": 250, "weight": 16},
            {"name": "telegram-gift-sticker-14-DkPuZ38B", "label": "Pepe-стикер", "art": "telegram-gift-sticker-14-DkPuZ38B", "tier": "rare", "value": 450, "weight": 12},
            {"name": "gold-frog-animation-DXkno6KH", "label": "Золотая жаба", "art": "gold-frog-animation-DXkno6KH", "tier": "legendary", "value": 900, "weight": 9},
            {"name": "arena-gift-COM6Xf24", "label": "Кубок", "art": "arena-gift-COM6Xf24", "tier": "epic", "value": 2000, "weight": 6},
            {"name": "pepe-gift-BWF9pZUK", "label": "Pepe Gift", "art": "pepe-gift-BWF9pZUK", "tier": "epic", "value": 4200, "weight": 4},
            {"name": "slot-machine-sticker-h-Hzp_eD", "label": "Слот-машина", "art": "slot-machine-sticker-h-Hzp_eD", "tier": "legendary", "value": 11000, "weight": 2},
            {"name": "diamonds-animation-H5_uiRtF", "label": "Алмаз", "art": "diamonds-animation-H5_uiRtF", "tier": "legendary", "value": 30000, "weight": 0.8},
        ],
    },
}
PLINKO_MULTIPLIERS = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 50.0]
PLINKO_ROWS = 12

SLOT_SYMBOLS = [
    {"name": "diamonds-animation-H5_uiRtF", "label": "РђР»РјР°Р·", "multiplier": 50.0, "weight": 3},
    {"name": "pepe-gift-BWF9pZUK", "label": "Pepe Gift", "multiplier": 20.0, "weight": 7},
    {"name": "star-CoPB0XrJ", "label": "Р—РІРµР·РґР°", "multiplier": 10.0, "weight": 10},
    {"name": "gold-frog-animation-DXkno6KH", "label": "Р—РѕР»РѕС‚Р°СЏ Р¶Р°Р±Р°", "multiplier": 8.0, "weight": 12},
    {"name": "peach-animation-DiUY_FhD", "label": "РџРµСЂСЃРёРє", "multiplier": 5.0, "weight": 16},
    {"name": "virus-box-DcR_E7bm", "label": "Р’РёСЂСѓСЃ-Р±РѕРєСЃ", "multiplier": 3.0, "weight": 18},
]

LABELS = {entry["name"]: entry["label"] for entry in SLOT_SYMBOLS}
for _case in CASES.values():
    for _prize in _case["prizes"]:
        LABELS[_prize["name"]] = _prize["label"]

# Upgrade catalogue: every Lottie gift with its star value. The upgrader stakes
# the source value and pays the target value at 95% of the fair ratio.
GIFT_CATALOG: list[dict[str, Any]] = [
    {"art": "virus-good-K0khb3sp", "label": "Антивирус", "tier": "rare", "value": 40},
    {"art": "minecraft-block-CiRkSOs6", "label": "Блок", "tier": "common", "value": 50},
    {"art": "star-CoPB0XrJ", "label": "Звезда", "tier": "rare", "value": 50},
    {"art": "telegram-gift-sticker-1-B0bPyv5m", "label": "Стикер I", "tier": "common", "value": 55},
    {"art": "telegram-gift-sticker-5-BAGAiB2D", "label": "Сердце", "tier": "epic", "value": 100},
    {"art": "InstantRamen", "label": "Рамен", "tier": "common", "value": 100},
    {"art": "peach-animation-DiUY_FhD", "label": "Персик", "tier": "rare", "value": 120},
    {"art": "snake-box", "label": "Змеиный бокс", "tier": "rare", "value": 160},
    {"art": "telegram-gift-sticker-14-DkPuZ38B", "label": "Pepe-стикер", "tier": "rare", "value": 180},
    {"art": "bunny-anim-d6GrZl2p", "label": "Мишка", "tier": "rare", "value": 250},
    {"art": "virus-box-DcR_E7bm", "label": "Вирус-бокс", "tier": "epic", "value": 280},
    {"art": "pepe-karate-CBS7k17P", "label": "Pepe Karate", "tier": "rare", "value": 450},
    {"art": "gold-frog-animation-DXkno6KH", "label": "Золотая жаба", "tier": "legendary", "value": 900},
    {"art": "virus-spin-DX6nhKtj", "label": "Вирус-спин", "tier": "epic", "value": 1200},
    {"art": "arena-gift-COM6Xf24", "label": "Кубок", "tier": "epic", "value": 2000},
    {"art": "pepe-gift-BWF9pZUK", "label": "Pepe Gift", "tier": "epic", "value": 4200},
    {"art": "slot-machine-sticker-h-Hzp_eD", "label": "Слот-машина", "tier": "legendary", "value": 11000},
    {"art": "diamonds-animation-H5_uiRtF", "label": "Алмаз", "tier": "legendary", "value": 30000},
]
GIFT_BY_ART = {gift["art"]: gift for gift in GIFT_CATALOG}
GIFT_VALUES = {gift["art"]: int(gift["value"]) for gift in GIFT_CATALOG}


# ---------------------------------------------------------------------------
# Requests
# ---------------------------------------------------------------------------


class CaseRequest(BaseModel):
    case_id: str = Field(min_length=2, max_length=32)
    bet: int = Field(gt=0, le=MAX_BET)


class CrashRequest(BaseModel):
    bet: int = Field(gt=0, le=MAX_BET)


class CrashCashoutRequest(BaseModel):
    round_id: str = Field(min_length=8, max_length=64)
    multiplier: float = Field(gt=0, le=CRASH_MAX)


class PlinkoRequest(BaseModel):
    bet: int = Field(gt=0, le=MAX_BET)
    rows: int = Field(default=PLINKO_ROWS, ge=8, le=16)


class MinesRequest(BaseModel):
    bet: int = Field(gt=0, le=MAX_BET)
    mines: int = Field(default=3, ge=1, le=24)


class MinesRevealRequest(BaseModel):
    round_id: str = Field(min_length=8, max_length=64)
    index: int = Field(ge=0, le=24)


class MinesCashoutRequest(BaseModel):
    round_id: str = Field(min_length=8, max_length=64)


class SlotsRequest(BaseModel):
    bet: int = Field(gt=0, le=MAX_BET)


class UpgradeRequest(BaseModel):
    source: str = Field(min_length=2, max_length=64)
    target: str = Field(min_length=2, max_length=64)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _weighted_pick(entries: list[dict[str, Any]]) -> dict[str, Any]:
    total = sum(int(entry["weight"]) for entry in entries)
    roll = secrets.randbelow(total)
    for entry in entries:
        roll -= int(entry["weight"])
        if roll < 0:
            return entry
    return entries[-1]


def _roll_win(user_id: int, chance: float | None = None) -> bool:
    """Fixed server-side chance. Never reads winChanceMod."""
    rate = WIN_CHANCE if chance is None else chance
    return secrets.randbelow(100_000) < int(round(rate * 100_000))


def _pick_case_prize(prizes: list[dict[str, Any]], user_id: int) -> dict[str, Any]:
    ranked = sorted(prizes, key=lambda item: int(item["value"]), reverse=True)
    if _roll_win(user_id):
        return ranked[0]
    return secrets.choice(ranked[1:]) if len(ranked) > 1 else ranked[0]


def _path_for_slot(slot_index: int, rows: int) -> list[int]:
    bits = [1] * slot_index + [0] * (rows - slot_index)
    secrets.SystemRandom().shuffle(bits)
    return bits


def _log_result(user_id: int, win: bool) -> None:
    logger.info("Game result: user_id=%s, win=%s", user_id, str(bool(win)).lower())


def _mines_multiplier(mines: int, revealed: int) -> float:
    if revealed <= 0:
        return 1.0
    value = 0.97
    for step in range(revealed):
        remaining = 25 - mines - step
        if remaining <= 0:
            return 0.0
        value *= (25 - step) / remaining
    return round(value, 4)


def _purge() -> None:
    now = time.time()
    for store, ttl in ((_crash_rounds, CRASH_ROUND_TTL), (_mines_rounds, MINE_ROUND_TTL)):
        stale = [key for key, value in store.items() if now - value.get("created_at", 0) > ttl]
        for key in stale:
            store.pop(key, None)


def _ensure_balance(user: User, amount: int) -> None:
    if int(user.balance) < int(amount):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="РќРµРґРѕСЃС‚Р°С‚РѕС‡РЅРѕ Р·РІС‘Р·Рґ")


def _wallet(user: User) -> dict[str, int]:
    return {"balance": int(user.balance), "max_win": int(user.max_win)}


def _ensure_round_owner(round_state: dict[str, Any], user: User) -> None:
    if int(round_state["user_id"]) != int(user.id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Р§СѓР¶РѕР№ СЂР°СѓРЅРґ")


# ---------------------------------------------------------------------------
# Public catalog / health
# ---------------------------------------------------------------------------


@router.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "game": "JACKPOT CASINO",
        "version": "2.0.0",
        "production": PRODUCTION,
        "crash_growth": CRASH_GROWTH,
        "plinko_rows": PLINKO_ROWS,
        "cooldown_seconds": CASE_COOLDOWN_SECONDS,
    }


@router.get("/catalog")
def catalog() -> dict[str, Any]:
    return {
        "cases": [
            (lambda ranked: {
                "id": case_id,
                "name": case["name"],
                "price": case["price"],
                "cover": case["cover"],
                "prizes": [
                    {
                        "name": prize["name"],
                        "label": prize["label"],
                        "art": prize["art"],
                        "tier": prize["tier"],
                        "value": prize["value"],
                        "chance": round(WIN_CHANCE, 4) if index == 0
                        else round((1 - WIN_CHANCE) / max(1, len(ranked) - 1), 4),
                    }
                    for index, prize in enumerate(ranked)
                ],
            })(sorted(case["prizes"], key=lambda item: int(item["value"]), reverse=True))
            for case_id, case in CASES.items()
        ],
        "limits": {
            "min_bet": 1,
            "max_bet": MAX_BET,
            "min_deposit": 300,
            "max_deposit": 5000,
        },
        "plinko_multipliers": PLINKO_MULTIPLIERS,
        "slot_symbols": SLOT_SYMBOLS,
        "gifts": GIFT_CATALOG,
        "cases_enabled": CASES_ENABLED,
        "upgrade_enabled": UPGRADE_ENABLED,
    }


# ---------------------------------------------------------------------------
# Cases
# ---------------------------------------------------------------------------


@router.post("/case")
async def play_case(
    request: CaseRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    ensure_not_banned(user)
    if not CASES_ENABLED:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="ВРЕМЕННО НЕ РАБОТАЕТ")
    case = CASES.get(request.case_id)
    if case is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="РљРµР№СЃ РЅРµ РЅР°Р№РґРµРЅ")
    if int(request.bet) != int(case["price"]):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="РЎС‚Р°РІРєР° РґРѕР»Р¶РЅР° СЃРѕРІРїР°РґР°С‚СЊ СЃ С†РµРЅРѕР№ РєРµР№СЃР°")

    retry_after = cooldown_seconds(user)
    if retry_after > 0:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"РљСѓР»РґР°СѓРЅ РєРµР№СЃР°: {retry_after} СЃ",
            headers={"Retry-After": str(retry_after)},
        )

    _ensure_balance(user, request.bet)
    add_wager(user, request.bet)
    prize = _pick_case_prize(case["prizes"], user.id)
    value = int(prize["value"])
    multiplier = round(value / int(case["price"]), 4)
    _log_result(user.id, multiplier > 1)

    debit(user, request.bet)
    credit_winnings(user, value)
    user.case_cooldown_until = utcnow() + timedelta(seconds=CASE_COOLDOWN_SECONDS)

    record_bet(
        session,
        user.id,
        game="case",
        wager=int(case["price"]),
        multiplier=multiplier,
        payout=value,
        prize=str(prize["label"]),
        detail={"case_id": request.case_id, "prize": prize["name"]},
    )
    await session.commit()
    await session.refresh(user)

    return {
        "game": "case",
        "case_id": request.case_id,
        "prize": {
            "name": prize["name"],
            "label": prize["label"],
            "art": prize["art"],
            "tier": prize["tier"],
            "payout": value,
            "multiplier": multiplier,
        },
        "cooldown_seconds": CASE_COOLDOWN_SECONDS,
        "cooldown_until": user.case_cooldown_until.replace(microsecond=0).isoformat() + "Z"
        if user.case_cooldown_until
        else None,
        "server_seed": secrets.token_hex(8),
        **_wallet(user),
    }


# ---------------------------------------------------------------------------
# Mines
# ---------------------------------------------------------------------------


@router.post("/mines")
async def mines_start(
    request: MinesRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    ensure_not_banned(user)
    _ensure_balance(user, request.bet)
    add_wager(user, request.bet)

    mines = secrets.SystemRandom().sample(range(25), request.mines)
    debit(user, request.bet)
    bet = record_bet(
        session,
        user.id,
        game="mines",
        wager=request.bet,
        multiplier=1.0,
        payout=0,
        prize=None,
        detail={"mines": request.mines},
    )
    await session.flush()
    bet_id = bet.id
    await session.commit()
    await session.refresh(user)

    round_id = uuid.uuid4().hex
    with _lock:
        _purge()
        _mines_rounds[round_id] = {
            "created_at": time.time(),
            "user_id": user.id,
            "bet": int(request.bet),
            "bet_id": bet_id,
            "mines": set(mines),
            "mines_count": request.mines,
            "revealed": set(),
            "active": True,
        }

    return {
        "game": "mines",
        "round_id": round_id,
        "mines_count": request.mines,
        "safe_cells": 25 - request.mines,
        "revealed_count": 0,
        "multiplier": 1.0,
        "next_multiplier": _mines_multiplier(request.mines, 1),
        **_wallet(user),
    }


@router.post("/mines/reveal")
async def mines_reveal(
    request: MinesRevealRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    ensure_not_banned(user)
    with _lock:
        round_state = _mines_rounds.get(request.round_id)
        if round_state is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Р Р°СѓРЅРґ РЅРµ РЅР°Р№РґРµРЅ РёР»Рё РёСЃС‚С‘Рє")
        _ensure_round_owner(round_state, user)
        if not round_state["active"]:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Р Р°СѓРЅРґ СѓР¶Рµ Р·Р°РІРµСЂС€С‘РЅ")

        revealed: set[int] = round_state["revealed"]
        if request.index in revealed:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="РљР»РµС‚РєР° СѓР¶Рµ РѕС‚РєСЂС‹С‚Р°")

        mine_set: set[int] = round_state["mines"]
        mines_count = int(round_state["mines_count"])
        bet_id = int(round_state["bet_id"])
        safe_chance = MINES_SAFE_CHANCE_RESTRICTED if user.id in RESTRICTED_IDS else MINES_SAFE_CHANCE
        safe = secrets.randbelow(100_000) < int(round(safe_chance * 100_000))
        _log_result(user.id, safe)

        if not safe:
            round_state["active"] = False
            hit = True
            revealed_count = len(revealed)
            mines_list = sorted(mine_set | {request.index})
        else:
            revealed.add(request.index)
            hit = False
            revealed_count = len(revealed)
            multiplier = _mines_multiplier(mines_count, revealed_count)
            safe_left = 25 - mines_count - revealed_count
            next_multiplier = _mines_multiplier(mines_count, revealed_count + 1) if safe_left > 0 else 0.0

    if hit:
        bet_row = await session.get(Bet, bet_id)
        if bet_row is not None:
            bet_row.payout = 0
            bet_row.multiplier = 0.0
            bet_row.prize = "РњРёРЅР°"
            bet_row.detail = {**(bet_row.detail or {}), "lost": True}
        await session.commit()
        return {
            "game": "mines",
            "safe": False,
            "game_over": True,
            "index": request.index,
            "multiplier": 0.0,
            "payout": 0,
            "revealed_count": revealed_count,
            "mines": mines_list,
            **_wallet(user),
        }

    return {
        "game": "mines",
        "safe": True,
        "game_over": False,
        "index": request.index,
        "revealed_count": revealed_count,
        "multiplier": multiplier,
        "next_multiplier": next_multiplier,
        "potential_payout": round(int(round_state["bet"]) * multiplier, 2),
        "mines_left": mines_count,
        **_wallet(user),
    }


@router.post("/mines/cashout")
async def mines_cashout(
    request: MinesCashoutRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    ensure_not_banned(user)
    with _lock:
        round_state = _mines_rounds.get(request.round_id)
        if round_state is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Р Р°СѓРЅРґ РЅРµ РЅР°Р№РґРµРЅ РёР»Рё РёСЃС‚С‘Рє")
        _ensure_round_owner(round_state, user)
        if not round_state["active"]:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Р Р°СѓРЅРґ СѓР¶Рµ Р·Р°РІРµСЂС€С‘РЅ")
        if not round_state["revealed"]:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="РЎРЅР°С‡Р°Р»Р° РѕС‚РєСЂРѕР№С‚Рµ РєР»РµС‚РєСѓ")

        round_state["active"] = False
        revealed_count = len(round_state["revealed"])
        mines_count = int(round_state["mines_count"])
        bet_id = int(round_state["bet_id"])
        round_bet = int(round_state["bet"])
        mines_list = sorted(round_state["mines"])
        multiplier = _mines_multiplier(mines_count, revealed_count)
        payout = int(round(round_bet * multiplier))

    locked = await lock_user(session, user.id)
    if locked is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="РџРѕР»СЊР·РѕРІР°С‚РµР»СЊ РЅРµ РЅР°Р№РґРµРЅ")
    credit_winnings(locked, payout)
    bet_row = await session.get(Bet, bet_id)
    if bet_row is not None:
        bet_row.payout = payout
        bet_row.multiplier = multiplier
        bet_row.prize = "РљСЌС€Р°СѓС‚"
        bet_row.detail = {**(bet_row.detail or {}), "revealed": revealed_count}
    await session.commit()
    await session.refresh(locked)

    return {
        "game": "mines",
        "payout": payout,
        "multiplier": multiplier,
        "revealed_count": revealed_count,
        "mines": mines_list,
        **_wallet(locked),
    }


# ---------------------------------------------------------------------------
# Crash
# ---------------------------------------------------------------------------


@router.post("/crash")
async def crash_start(
    request: CrashRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    ensure_not_banned(user)
    _ensure_balance(user, request.bet)
    add_wager(user, request.bet)

    won = _roll_win(user.id)
    if won:
        crash_point = round(50.0 + secrets.randbelow(int(CRASH_MAX - 50) + 1), 2)
    else:
        crash_point = 1.0
    crash_point = min(CRASH_MAX, max(1.0, crash_point))
    _log_result(user.id, won)

    debit(user, request.bet)
    bet = record_bet(
        session,
        user.id,
        game="crash",
        wager=request.bet,
        multiplier=0.0,
        payout=0,
        prize=None,
        detail={"crash_point": crash_point},
    )
    await session.flush()
    bet_id = bet.id
    await session.commit()
    await session.refresh(user)

    round_id = uuid.uuid4().hex
    with _lock:
        _purge()
        _crash_rounds[round_id] = {
            "created_at": time.time(),
            "user_id": user.id,
            "bet": int(request.bet),
            "bet_id": bet_id,
            "crash_point": crash_point,
            "cashed": False,
            "busted": False,
        }

    return {
        "game": "crash",
        "round_id": round_id,
        "crash_point": crash_point,
        "growth": CRASH_GROWTH,
        "max_multiplier": CRASH_MAX,
        **_wallet(user),
    }


@router.post("/crash/cashout")
async def crash_cashout(
    request: CrashCashoutRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    ensure_not_banned(user)
    with _lock:
        round_state = _crash_rounds.get(request.round_id)
        if round_state is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Р Р°СѓРЅРґ РЅРµ РЅР°Р№РґРµРЅ РёР»Рё РёСЃС‚С‘Рє")
        _ensure_round_owner(round_state, user)
        if round_state["cashed"]:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="РЎС‚Р°РІРєР° СѓР¶Рµ Р·Р°Р±СЂР°РЅР°")
        if round_state["busted"]:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Р Р°СѓРЅРґ СѓР¶Рµ СЃРіРѕСЂРµР»")

        elapsed = max(0.0, time.time() - float(round_state["created_at"]))
        server_multiplier = min(CRASH_MAX, math.exp(CRASH_GROWTH * elapsed))
        crash_point = float(round_state["crash_point"])

        if server_multiplier >= crash_point:
            round_state["busted"] = True
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Р Р°СѓРЅРґ СЃРіРѕСЂРµР» РґРѕ РєСЌС€Р°СѓС‚Р°")
        if request.multiplier > server_multiplier + 0.25:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="РњРЅРѕР¶РёС‚РµР»СЊ РѕРїРµСЂРµР¶Р°РµС‚ СЃРµСЂРІРµСЂРЅРѕРµ РІСЂРµРјСЏ")

        credited_multiplier = round(min(request.multiplier, server_multiplier, crash_point), 4)
        if credited_multiplier < 1.0:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="РљСЌС€Р°СѓС‚ РЅРёР¶Рµ 1.00Г— РЅРµРІРѕР·РјРѕР¶РµРЅ")

        round_state["cashed"] = True
        bet_id = int(round_state["bet_id"])
        round_bet = int(round_state["bet"])
        payout = int(round(round_bet * credited_multiplier))

    locked = await lock_user(session, user.id)
    if locked is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="РџРѕР»СЊР·РѕРІР°С‚РµР»СЊ РЅРµ РЅР°Р№РґРµРЅ")
    credit_winnings(locked, payout)
    bet_row = await session.get(Bet, bet_id)
    if bet_row is not None:
        bet_row.payout = payout
        bet_row.multiplier = credited_multiplier
        bet_row.prize = "РљСЌС€Р°СѓС‚"
    await session.commit()
    await session.refresh(locked)

    return {
        "game": "crash",
        "round_id": request.round_id,
        "multiplier": credited_multiplier,
        "payout": payout,
        "crash_point": crash_point,
        **_wallet(locked),
    }


# ---------------------------------------------------------------------------
# Plinko
# ---------------------------------------------------------------------------


@router.post("/plinko")
async def plinko_drop(
    request: PlinkoRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    ensure_not_banned(user)
    if request.rows != PLINKO_ROWS:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"РџРѕРґРґРµСЂР¶РёРІР°РµС‚СЃСЏ {PLINKO_ROWS} СЂСЏРґРѕРІ")
    _ensure_balance(user, request.bet)
    add_wager(user, request.bet)

    winning_slot = PLINKO_MULTIPLIERS.index(max(PLINKO_MULTIPLIERS))
    if _roll_win(user.id):
        slot_index = winning_slot
    else:
        slot_index = next(
            index for index, value in enumerate(PLINKO_MULTIPLIERS) if value <= 1 and index != winning_slot
        )
    path = _path_for_slot(slot_index, request.rows)
    multiplier = PLINKO_MULTIPLIERS[slot_index]
    payout = int(round(request.bet * multiplier))
    _log_result(user.id, multiplier > 1)

    debit(user, request.bet)
    credit_winnings(user, payout)
    record_bet(
        session,
        user.id,
        game="plinko",
        wager=request.bet,
        multiplier=multiplier,
        payout=payout,
        prize=f"Р›СѓРЅРєР° {slot_index}",
        detail={"path": path, "slot_index": slot_index},
    )
    await session.commit()
    await session.refresh(user)

    return {
        "game": "plinko",
        "rows": request.rows,
        "path": path,
        "slot_index": slot_index,
        "multiplier": multiplier,
        "payout": payout,
        **_wallet(user),
    }


# ---------------------------------------------------------------------------
# Upgrade
# ---------------------------------------------------------------------------


@router.post("/upgrade")
async def upgrade_spin(
    request: UpgradeRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    ensure_not_banned(user)
    if not UPGRADE_ENABLED:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="ВРЕМЕННО НЕ РАБОТАЕТ")

    source = GIFT_BY_ART.get(request.source)
    target = GIFT_BY_ART.get(request.target)
    if source is None or target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Предмет не найден")
    if source["art"] == target["art"]:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Выберите разные предметы")

    source_value = int(source["value"])
    target_value = int(target["value"])
    if target_value <= source_value:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Цель должна быть дороже")
    _ensure_balance(user, source_value)
    add_wager(user, source_value)

    # 95% of the fair ratio bet/target, expressed in basis points.
    chance_bp = int(round(source_value / target_value * 9500))
    chance_bp = max(1, min(9500, chance_bp))
    roll_bp = secrets.randbelow(10000)
    won = roll_bp < chance_bp

    debit(user, source_value)
    payout = target_value if won else 0
    if won:
        credit_winnings(user, target_value)

    record_bet(
        session,
        user.id,
        game="upgrade",
        wager=source_value,
        multiplier=round(target_value / source_value, 4) if won else 0.0,
        payout=payout,
        prize=str(target["label"]) if won else str(source["label"]),
        detail={
            "source": source["art"],
            "target": target["art"],
            "chance_bp": chance_bp,
            "roll_bp": roll_bp,
            "won": won,
        },
    )
    await session.commit()
    await session.refresh(user)

    return {
        "game": "upgrade",
        "won": won,
        "chance_bp": chance_bp,
        "roll_bp": roll_bp,
        "source": source,
        "target": target,
        "payout": payout,
        **_wallet(user),
    }


# ---------------------------------------------------------------------------
# Slots
# ---------------------------------------------------------------------------


@router.post("/slots")
async def slots_spin(
    request: SlotsRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    ensure_not_banned(user)
    _ensure_balance(user, request.bet)
    add_wager(user, request.bet)

    if _roll_win(user.id):
        entry = secrets.choice(SLOT_SYMBOLS)
        reels = [entry["name"]] * 3
        multiplier = float(entry["multiplier"])
        line = "Три " + LABELS.get(entry["name"], "символа")
    else:
        reels = [entry["name"] for entry in secrets.SystemRandom().sample(SLOT_SYMBOLS, 3)]
        multiplier = 0.0
        line = "Пустая линия"
    _log_result(user.id, multiplier > 0)

    payout = int(round(request.bet * multiplier))
    debit(user, request.bet)
    credit_winnings(user, payout)
    record_bet(
        session,
        user.id,
        game="slots",
        wager=request.bet,
        multiplier=multiplier,
        payout=payout,
        prize=line,
        detail={"reels": reels},
    )
    await session.commit()
    await session.refresh(user)

    return {
        "game": "slots",
        "reels": reels,
        "multiplier": multiplier,
        "payout": payout,
        "win": multiplier > 0,
        "line": line,
        **_wallet(user),
    }
