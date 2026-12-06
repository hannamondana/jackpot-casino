"""aiogram 3 bot for JACKPOT CASINO (NetGram API)."""

from __future__ import annotations

import asyncio
import logging
import re

from aiogram import Bot, Dispatcher, F
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer
from aiogram.exceptions import TelegramRetryAfter
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    CallbackQuery,
    ErrorEvent,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    Message,
    PreCheckoutQuery,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
    WebAppInfo,
)
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.config import ADMIN_IDS, BOT_API_BASE, BOT_TOKEN, WEBAPP_URL
from app.database import SessionLocal, init_db
from app.models import AdminLog, Bet, User, Withdrawal
from app.services import admin_log, utcnow

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("jackpot.bot")

REFERRAL_RE = re.compile(r"roulette_inviteCode(\d+)_adSegmentCodefriends")
REFERRAL_REWARD = 10

session = AiohttpSession(api=TelegramAPIServer.from_base(BOT_API_BASE))
dp = Dispatcher(storage=MemoryStorage())


class AdminStates(StatesGroup):
    grant_id = State()
    grant_amount = State()
    take_id = State()
    take_amount = State()
    chance_id = State()
    broadcast_text = State()


async def safe_answer(target, text: str | None = None, **kwargs):
    """Send an answer, waiting out Telegram flood control."""
    for attempt in range(6):
        try:
            if text is None:
                return await target.answer(**kwargs)
            return await target.answer(text, **kwargs)
        except TelegramRetryAfter as error:
            wait = int(getattr(error, "retry_after", 1) or 1)
            logger.warning("flood control on answer, retry in %ss (attempt %s)", wait, attempt + 1)
            await asyncio.sleep(wait + 0.2)
    logger.error("answer failed after retries: %s", text[:120])
    return None


async def safe_send(bot: Bot, chat_id: int, text: str, **kwargs):
    """Send a message with flood-control retries (broadcast, notifications)."""
    for attempt in range(6):
        try:
            return await bot.send_message(chat_id=chat_id, text=text, **kwargs)
        except TelegramRetryAfter as error:
            wait = int(getattr(error, "retry_after", 1) or 1)
            logger.warning("flood control on send to %s, retry in %ss", chat_id, wait)
            await asyncio.sleep(wait + 0.2)
    logger.error("send to %s failed after retries", chat_id)
    return None


@dp.error()
async def on_bot_error(event: ErrorEvent, bot: Bot) -> bool:
    error = event.exception
    if isinstance(error, TelegramRetryAfter):
        wait = int(getattr(error, "retry_after", 1) or 1)
        logger.warning("global flood control catch, sleeping %ss", wait)
        await asyncio.sleep(wait + 0.2)
        return True
    logger.exception("unhandled bot error", exc_info=error)
    return True


def create_bot() -> Bot:
    return Bot(token=BOT_TOKEN, session=session)


def play_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="рџЋ® РћС‚РєСЂС‹С‚СЊ РєР°Р·РёРЅРѕ", web_app=WebAppInfo(url=WEBAPP_URL))],
        ]
    )


def admin_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Р’С‹РґР°С‚СЊ Р·РІРµР·РґС‹"), KeyboardButton(text="Р—Р°Р±СЂР°С‚СЊ Р·РІРµР·РґС‹")],
            [KeyboardButton(text="РР·РјРµРЅРёС‚СЊ С€Р°РЅСЃ"), KeyboardButton(text="РЎРґРµР»Р°С‚СЊ СЂР°СЃСЃС‹Р»РєСѓ")],
            [KeyboardButton(text="РћС‚РјРµРЅР°")],
        ],
        resize_keyboard=True,
    )


def chance_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="+", callback_data="chance:+"),
                InlineKeyboardButton(text="-", callback_data="chance:-"),
                InlineKeyboardButton(text="РЎР±СЂРѕСЃ", callback_data="chance:reset"),
            ]
        ]
    )


def welcome_text(user: User, is_new: bool) -> str:
    name = user.first_name or "РёРіСЂРѕРє"
    if is_new:
        return (
            f"Р”РѕР±СЂРѕ РїРѕР¶Р°Р»РѕРІР°С‚СЊ РІ JACKPOT CASINO, {name}!\n\n"
            "РџСЏС‚СЊ СЃС‚РѕР»РѕРІ, Р·РІС‘Р·РґС‹ РІРјРµСЃС‚Рѕ С„РёС€РµРє. РћС‚РєСЂС‹РІР°Р№С‚Рµ РєРµР№СЃС‹, Р»РѕРІРёС‚Рµ РєСЂР°С€, "
            "СЃРѕР±РёСЂР°Р№С‚Рµ Р°Р»РјР°Р·С‹ РІ РјРёРЅР°С….\n\n"
            "Р–РјРёС‚Рµ В«РРіСЂР°С‚СЊВ», С‡С‚РѕР±С‹ РѕС‚РєСЂС‹С‚СЊ РїСЂРёР»РѕР¶РµРЅРёРµ."
        )
    return (
        f"РЎ РІРѕР·РІСЂР°С‰РµРЅРёРµРј, {name}!\n\n"
        f"Р‘Р°Р»Р°РЅСЃ: {user.balance} в…\n"
        f"РњР°РєСЃРёРјР°Р»СЊРЅС‹Р№ РІС‹РёРіСЂС‹С€: {user.max_win} в…\n\n"
        "Р–РјРёС‚Рµ В«РРіСЂР°С‚СЊВ», С‡С‚РѕР±С‹ РІРµСЂРЅСѓС‚СЊСЃСЏ Р·Р° СЃС‚РѕР»."
    )


async def upsert_user(telegram_user, referral_id: int | None = None) -> tuple[User, bool, int | None]:
    """Create or update a user without racing on the primary key.

    `merge` performs a SELECT by id and only inserts when the row is absent.
    IntegrityError can still happen when two updates race, so the whole block
    is retried with a fresh session.
    """
    for attempt in range(3):
        async with SessionLocal() as db:
            try:
                existing = await db.get(User, telegram_user.id)
                if existing is not None:
                    existing.first_name = telegram_user.first_name
                    existing.last_name = telegram_user.last_name
                    existing.username = telegram_user.username
                    if existing.referred_by is None and referral_id is not None:
                        existing.referred_by = referral_id
                    user = existing
                else:
                    candidate = User(
                        id=telegram_user.id,
                        first_name=telegram_user.first_name,
                        last_name=telegram_user.last_name,
                        username=telegram_user.username,
                        balance=0,
                        max_win=0,
                        referred_by=referral_id,
                    )
                    user = await db.merge(candidate)

                is_new = user in db.new
                inviter_rewarded: int | None = None

                if is_new and referral_id is not None and referral_id != telegram_user.id:
                    inviter = await db.get(User, referral_id)
                    if inviter is not None and not inviter.is_banned:
                        inviter.balance = int(inviter.balance) + REFERRAL_REWARD
                        db.add(
                            Bet(
                                user_id=inviter.id,
                                game="referral",
                                wager=0,
                                multiplier=0.0,
                                payout=REFERRAL_REWARD,
                                prize="Р РµС„РµСЂР°Р»",
                                detail={"invited_id": telegram_user.id},
                            )
                        )
                        inviter_rewarded = inviter.id

                await db.commit()
                await db.refresh(user)
                return user, is_new, inviter_rewarded
            except IntegrityError:
                await db.rollback()
                logger.warning("upsert_user race for id=%s, attempt=%s", telegram_user.id, attempt + 1)
                if attempt == 2:
                    raise
                await asyncio.sleep(0.05 * (attempt + 1))

    raise RuntimeError("upsert_user failed")


@dp.message(CommandStart())
async def on_start(message: Message, command: CommandObject) -> None:
    if message.from_user is None:
        return
    referral_id = None
    if command.args:
        match = REFERRAL_RE.fullmatch(command.args.strip())
        if match:
            referral_id = int(match.group(1))

    user, is_new, inviter_rewarded = await upsert_user(message.from_user, referral_id)
    if inviter_rewarded is not None:
        logger.info("referral reward user=%s inviter=%s", user.id, inviter_rewarded)

    await safe_answer(message, 
        "рџ‘‹ Р”РћР‘Р Рћ РџРћР–РђР›РћР’РђРўР¬ Р’ <b>JACKPOT CASINO</b> рџЋ°",
        reply_markup=play_keyboard(),
        parse_mode="HTML",
    )


@dp.pre_checkout_query()
async def on_pre_checkout(query: PreCheckoutQuery) -> None:
    async with SessionLocal() as db:
        user = await db.get(User, query.from_user.id)
    banned = bool(user and user.is_banned)
    await safe_answer(query, ok=not banned, error_message="РђРєРєР°СѓРЅС‚ Р·Р°Р±Р»РѕРєРёСЂРѕРІР°РЅ" if banned else "")
    logger.info("pre_checkout user=%s amount=%s ok=%s", query.from_user.id, query.total_amount, not banned)


@dp.message(F.successful_payment)
async def on_successful_payment(message: Message) -> None:
    payment = message.successful_payment
    if payment is None or message.from_user is None:
        return

    stars = int(payment.total_amount)
    await upsert_user(message.from_user)
    async with SessionLocal() as db:
        user = await db.get(User, message.from_user.id)
        if user is None:
            raise RuntimeError("user disappeared after upsert")
        user.balance = int(user.balance) + stars
        user.username = message.from_user.username
        db.add(
            Bet(
                user_id=user.id,
                game="deposit",
                wager=0,
                multiplier=0.0,
                payout=stars,
                prize="Telegram Stars",
                detail={"charge_id": payment.telegram_payment_charge_id},
            )
        )
        await db.commit()
        balance = user.balance

    logger.info("successful_payment user=%s stars=%s charge=%s", message.from_user.id, stars, payment.telegram_payment_charge_id)
    await safe_answer(message, 
        f"РџРѕРїРѕР»РЅРµРЅРёРµ РЅР° {stars} в… РїСЂРѕС€Р»Рѕ.\nР‘Р°Р»Р°РЅСЃ: {balance} в…\n\nРЈРґР°С‡Рё Р·Р° СЃС‚РѕР»Р°РјРё.",
        reply_markup=play_keyboard(),
    )


# ---------------------------------------------------------------------------
# Admin panel in Telegram
# ---------------------------------------------------------------------------


def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


async def admin_balance_change(admin_id: int, target_id: int, delta: int, action: str) -> int | None:
    async with SessionLocal() as db:
        user = await db.get(User, target_id)
        if user is None:
            return None
        if delta < 0 and int(user.balance) < -delta:
            return None
        user.balance = int(user.balance) + delta
        admin_log(db, admin_id, action, target_id, {"delta": delta})
        await db.commit()
        await db.refresh(user)
        balance = int(user.balance)
    logger.info("admin=%s action=%s target=%s delta=%s balance=%s", admin_id, action, target_id, delta, balance)
    return balance


async def admin_chance_change(admin_id: int, target_id: int, mode: str) -> float | None:
    async with SessionLocal() as db:
        user = await db.get(User, target_id)
        if user is None:
            return None
        current = float(user.win_chance_mod or 1.5)
        if mode == "reset":
            updated = 1.5
        elif mode == "+":
            updated = current + 0.5
        else:
            updated = current - 0.5
        updated = round(max(0.0, min(100.0, updated)), 1)
        user.win_chance_mod = updated
        admin_log(db, admin_id, "winchance", target_id, {"from": current, "to": updated, "mode": mode})
        await db.commit()
    logger.info("admin=%s winchance target=%s %s -> %s", admin_id, target_id, current, updated)
    return updated


async def ask_id(message: Message, state: FSMContext, next_state: State) -> None:
    await state.set_state(next_state)
    await safe_answer(message, "Р’РІРµРґРёС‚Рµ ID РїРѕР»СЊР·РѕРІР°С‚РµР»СЏ:")


async def parse_id(message: Message, state: FSMContext, next_state: State) -> int | None:
    try:
        target_id = int(message.text.strip())
    except (ValueError, AttributeError):
        await safe_answer(message, "РќСѓР¶РµРЅ С‡РёСЃР»РѕРІРѕР№ ID. РџРѕРїСЂРѕР±СѓР№С‚Рµ РµС‰С‘ СЂР°Р·:")
        return None
    await state.update_data(target_id=target_id)
    await state.set_state(next_state)
    return target_id


@dp.message(Command("admin"))
async def cmd_admin(message: Message, state: FSMContext) -> None:
    if message.from_user is None or not is_admin(message.from_user.id):
        await safe_answer(message, "РЈ РІР°СЃ РЅРµС‚ РїСЂР°РІ")
        return
    await state.clear()
    await safe_answer(message, "РђРґРјРёРЅ-РїР°РЅРµР»СЊ JACKPOT CASINO", reply_markup=admin_keyboard())
    logger.info("admin panel opened by %s", message.from_user.id)


@dp.message(F.text == "РћС‚РјРµРЅР°")
async def admin_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await safe_answer(message, "РћС‚РјРµРЅРµРЅРѕ", reply_markup=ReplyKeyboardRemove())


@dp.message(F.text == "Р’С‹РґР°С‚СЊ Р·РІРµР·РґС‹")
async def admin_grant_start(message: Message, state: FSMContext) -> None:
    if message.from_user is None or not is_admin(message.from_user.id):
        await safe_answer(message, "РЈ РІР°СЃ РЅРµС‚ РїСЂР°РІ")
        return
    await ask_id(message, state, AdminStates.grant_id)


@dp.message(F.text == "Р—Р°Р±СЂР°С‚СЊ Р·РІРµР·РґС‹")
async def admin_take_start(message: Message, state: FSMContext) -> None:
    if message.from_user is None or not is_admin(message.from_user.id):
        await safe_answer(message, "РЈ РІР°СЃ РЅРµС‚ РїСЂР°РІ")
        return
    await ask_id(message, state, AdminStates.take_id)


@dp.message(AdminStates.grant_id)
async def admin_grant_id(message: Message, state: FSMContext) -> None:
    if await parse_id(message, state, AdminStates.grant_amount) is not None:
        await safe_answer(message, "Р’РІРµРґРёС‚Рµ СЃСѓРјРјСѓ Рє РЅР°С‡РёСЃР»РµРЅРёСЋ:")


@dp.message(AdminStates.take_id)
async def admin_take_id(message: Message, state: FSMContext) -> None:
    if await parse_id(message, state, AdminStates.take_amount) is not None:
        await safe_answer(message, "Р’РІРµРґРёС‚Рµ СЃСѓРјРјСѓ Рє СЃРїРёСЃР°РЅРёСЋ:")


@dp.message(AdminStates.grant_amount)
async def admin_grant_amount(message: Message, state: FSMContext) -> None:
    if message.from_user is None:
        return
    try:
        amount = int(message.text.strip())
        if amount <= 0:
            raise ValueError
    except (ValueError, AttributeError):
        await safe_answer(message, "РќСѓР¶РЅР° РїРѕР»РѕР¶РёС‚РµР»СЊРЅР°СЏ СЃСѓРјРјР°:")
        return
    target_id = int((await state.get_data()).get("target_id", 0))
    balance = await admin_balance_change(message.from_user.id, target_id, amount, "grant")
    if balance is None:
        await safe_answer(message, "РџРѕР»СЊР·РѕРІР°С‚РµР»СЊ РЅРµ РЅР°Р№РґРµРЅ")
    else:
        await safe_answer(message, f"РќР°С‡РёСЃР»РµРЅРѕ {amount} в…. Р‘Р°Р»Р°РЅСЃ РїРѕР»СЊР·РѕРІР°С‚РµР»СЏ {target_id}: {balance} в…")
    await state.clear()


@dp.message(AdminStates.take_amount)
async def admin_take_amount(message: Message, state: FSMContext) -> None:
    if message.from_user is None:
        return
    try:
        amount = int(message.text.strip())
        if amount <= 0:
            raise ValueError
    except (ValueError, AttributeError):
        await safe_answer(message, "РќСѓР¶РЅР° РїРѕР»РѕР¶РёС‚РµР»СЊРЅР°СЏ СЃСѓРјРјР°:")
        return
    target_id = int((await state.get_data()).get("target_id", 0))
    balance = await admin_balance_change(message.from_user.id, target_id, -amount, "take")
    if balance is None:
        await safe_answer(message, "РџРѕР»СЊР·РѕРІР°С‚РµР»СЊ РЅРµ РЅР°Р№РґРµРЅ РёР»Рё РЅРµРґРѕСЃС‚Р°С‚РѕС‡РЅРѕ Р·РІС‘Р·Рґ")
    else:
        await safe_answer(message, f"РЎРїРёСЃР°РЅРѕ {amount} в…. Р‘Р°Р»Р°РЅСЃ РїРѕР»СЊР·РѕРІР°С‚РµР»СЏ {target_id}: {balance} в…")
    await state.clear()


@dp.message(F.text == "РР·РјРµРЅРёС‚СЊ С€Р°РЅСЃ")
async def admin_chance_start(message: Message, state: FSMContext) -> None:
    if message.from_user is None or not is_admin(message.from_user.id):
        await safe_answer(message, "РЈ РІР°СЃ РЅРµС‚ РїСЂР°РІ")
        return
    await ask_id(message, state, AdminStates.chance_id)


@dp.message(AdminStates.chance_id)
async def admin_chance_id(message: Message, state: FSMContext) -> None:
    target_id = await parse_id(message, state, AdminStates.chance_id)
    if target_id is None:
        return
    async with SessionLocal() as db:
        user = await db.get(User, target_id)
        if user is None:
            await safe_answer(message, "РџРѕР»СЊР·РѕРІР°С‚РµР»СЊ РЅРµ РЅР°Р№РґРµРЅ")
            await state.clear()
            return
        current = round(float(user.win_chance_mod or 1.5), 1)
    await safe_answer(message, f"ID {target_id} В· С‚РµРєСѓС‰РёР№ С€Р°РЅСЃ: {current}%. Р’С‹Р±РµСЂРёС‚Рµ РґРµР№СЃС‚РІРёРµ:", reply_markup=chance_keyboard())


@dp.callback_query(F.data.startswith("chance:"))
async def admin_chance_button(callback: CallbackQuery, state: FSMContext) -> None:
    if callback.from_user is None or not is_admin(callback.from_user.id):
        await safe_answer(callback, "РЈ РІР°СЃ РЅРµС‚ РїСЂР°РІ", show_alert=True)
        return
    target_id = int((await state.get_data()).get("target_id", 0))
    mode = callback.data.split(":", 1)[1]
    updated = await admin_chance_change(callback.from_user.id, target_id, mode)
    if updated is None:
        await safe_answer(callback, "РџРѕР»СЊР·РѕРІР°С‚РµР»СЊ РЅРµ РЅР°Р№РґРµРЅ", show_alert=True)
        return
    await safe_answer(callback, f"РЁР°РЅСЃ {updated}%")
    if callback.message:
        await callback.message.edit_text(f"ID {target_id} В· С‚РµРєСѓС‰РёР№ С€Р°РЅСЃ: {updated}%")
    await state.clear()


@dp.message(F.text == "РЎРґРµР»Р°С‚СЊ СЂР°СЃСЃС‹Р»РєСѓ")
async def admin_broadcast_start(message: Message, state: FSMContext) -> None:
    if message.from_user is None or not is_admin(message.from_user.id):
        await safe_answer(message, "РЈ РІР°СЃ РЅРµС‚ РїСЂР°РІ")
        return
    await state.set_state(AdminStates.broadcast_text)
    await safe_answer(message, "Р’РІРµРґРёС‚Рµ С‚РµРєСЃС‚ СЂР°СЃСЃС‹Р»РєРё:")


@dp.message(AdminStates.broadcast_text)
async def admin_broadcast_send(message: Message, bot: Bot, state: FSMContext) -> None:
    if message.from_user is None or not is_admin(message.from_user.id):
        await safe_answer(message, "РЈ РІР°СЃ РЅРµС‚ РїСЂР°РІ")
        await state.clear()
        return
    text = message.text or ""
    async with SessionLocal() as db:
        result = await db.execute(select(User.id))
        user_ids = [int(row[0]) for row in result.all()]
        admin_log(
            db,
            message.from_user.id,
            "broadcast",
            None,
            {"text": text, "total": len(user_ids)},
        )
        await db.commit()

    sent = 0
    for index, user_id in enumerate(user_ids, start=1):
        try:
            await safe_send(bot, user_id, text)
            sent += 1
        except Exception:
            logger.exception("broadcast failed for user=%s", user_id)
        if index % 20 == 0:
            await asyncio.sleep(0.5)

    logger.info("admin=%s broadcast sent=%s total=%s", message.from_user.id, sent, len(user_ids))
    await safe_answer(message, f"Р Р°СЃСЃС‹Р»РєР° РѕС‚РїСЂР°РІР»РµРЅР°: {sent} РёР· {len(user_ids)}")
    await state.clear()


@dp.callback_query(F.data.startswith("wd_paid:"))
async def withdrawal_paid(callback: CallbackQuery) -> None:
    if callback.from_user is None or not is_admin(callback.from_user.id):
        await safe_answer(callback, "РЈ РІР°СЃ РЅРµС‚ РїСЂР°РІ", show_alert=True)
        return
    try:
        withdrawal_id = int(callback.data.split(":", 1)[1])
    except (ValueError, IndexError):
        await safe_answer(callback, "РќРµРєРѕСЂСЂРµРєС‚РЅС‹Р№ ID Р·Р°СЏРІРєРё", show_alert=True)
        return

    async with SessionLocal() as db:
        withdrawal = await db.get(Withdrawal, withdrawal_id)
        if withdrawal is None:
            await safe_answer(callback, "Р—Р°СЏРІРєР° РЅРµ РЅР°Р№РґРµРЅР°", show_alert=True)
            return
        withdrawal.status = "paid"
        admin_log(
            db,
            callback.from_user.id,
            "withdrawal_paid",
            withdrawal.user_id,
            {"withdrawal_id": withdrawal_id, "amount": withdrawal.amount},
        )
        await db.commit()
        amount = withdrawal.amount
        target = withdrawal.user_id

    logger.info("admin=%s marked withdrawal=%s user=%s amount=%s as paid", callback.from_user.id, withdrawal_id, target, amount)
    await safe_answer(callback, "Р’С‹РїР»Р°С‡РµРЅРѕ")
    if callback.message:
        await callback.message.edit_reply_markup(reply_markup=None)


async def main() -> None:
    if not BOT_TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN РЅРµ Р·Р°РґР°РЅ")
    await init_db()
    bot = create_bot()
    logger.info("JACKPOT CASINO bot polling via %s", BOT_API_BASE)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
