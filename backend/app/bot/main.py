"""aiogram 3 bot for Jackpot Casino (NetGram API)."""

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
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from app.config import ADMIN_IDS, BOT_API_BASE, BOT_TOKEN, WEBAPP_URL
from app.database import SessionLocal, init_db
from app.gift_market import attributes_from_unique_gift, normalize_gift_name, price_for_gift
from app.models import AdminLog, Bet, PaymentCode, User, Withdrawal, utcnow
from app.services import admin_log, log_transaction

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("jackpotcasino.bot")

REFERRAL_RE = re.compile(r"roulette_inviteCode(\d+)_adSegmentCodefriends")
REFERRAL_REWARD = 10
PAYMENT_CODE_RE = re.compile(r"#\s*([A-Z0-9]{4})", re.IGNORECASE)

session = AiohttpSession(api=TelegramAPIServer.from_base(BOT_API_BASE))
dp = Dispatcher(storage=MemoryStorage())

# ГЛОБАЛЬНАЯ ПЕРЕМЕННАЯ БОТА (добавлено для импорта в main.py)
# Без токена бот не создаётся: API продолжает работать (dev-режим, игры).
bot = Bot(token=BOT_TOKEN, session=session) if BOT_TOKEN else None


class AdminStates(StatesGroup):
    grant_id = State()
    grant_amount = State()
    take_id = State()
    take_amount = State()
    chance_id = State()
    chance_value = State()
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


def play_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🎮 Открыть казино", web_app=WebAppInfo(url=WEBAPP_URL))],
        ]
    )


def admin_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Выдать звезды"), KeyboardButton(text="Забрать звезды")],
            [KeyboardButton(text="Изменить шанс"), KeyboardButton(text="Сделать рассылку")],
            [KeyboardButton(text="Отмена")],
        ],
        resize_keyboard=True,
    )


def chance_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="+", callback_data="chance:+"),
                InlineKeyboardButton(text="-", callback_data="chance:-"),
                InlineKeyboardButton(text="Сброс", callback_data="chance:reset"),
            ],
            [InlineKeyboardButton(text="✏️ Своё значение", callback_data="chance:custom")],
        ]
    )


async def upsert_user(telegram_user, referral_id: int | None = None) -> tuple[User, bool, int | None]:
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
                                prize="Реферал",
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
        "👋 ДОБРО ПОЖАЛОВАТЬ В <b>Jackpot Casino</b> 🎰",
        reply_markup=play_keyboard(),
        parse_mode="HTML",
    )


@dp.pre_checkout_query()
async def on_pre_checkout(query: PreCheckoutQuery) -> None:
    async with SessionLocal() as db:
        user = await db.get(User, query.from_user.id)
    banned = bool(user and user.is_banned)
    await safe_answer(query, ok=not banned, error_message="Аккаунт заблокирован" if banned else "")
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
        # Atomic credit: a concurrent bet must not overwrite the deposit.
        await db.execute(
            update(User).where(User.id == user.id).values(balance=User.balance + stars)
        )
        await db.refresh(user)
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
        f"Пополнение на {stars} ⭐ прошло.\nБаланс: {balance} ⭐\n\nУдачи за столами.",
        reply_markup=play_keyboard(),
    )


def _describe_gift(message: Message) -> dict:
    """Extract name, price modifiers and floor price from a gift service message."""
    if message.unique_gift is not None:
        info = message.unique_gift
        gift = info.gift
        name = normalize_gift_name(gift.base_name or gift.name or "") or "Unique Gift"
        attributes = attributes_from_unique_gift(gift)
        floor = getattr(info, "last_resale_star_count", None) or 0
        extra = {
            "gift_id": gift.gift_id,
            "unique_name": gift.name,
            "number": gift.number,
            "model": getattr(getattr(gift, "model", None), "name", None),
            "symbol": getattr(getattr(gift, "symbol", None), "name", None),
            "backdrop": getattr(getattr(gift, "backdrop", None), "name", None),
        }
    else:
        info = message.gift
        gift = info.gift
        sticker = getattr(gift, "sticker", None)
        raw_name = None
        for candidate in (
            getattr(gift, "id", None),
            getattr(sticker, "emoji", None),
            getattr(sticker, "custom_emoji_id", None),
            getattr(sticker, "file_unique_id", None),
        ):
            if candidate and not str(candidate).isdigit():
                raw_name = str(candidate)
                break
        name = normalize_gift_name(raw_name) or "Gift"
        attributes = []
        floor = int(getattr(gift, "star_count", 0) or 0)
        extra = {
            "gift_id": getattr(gift, "id", None),
            "emoji": getattr(sticker, "emoji", None),
            "star_count": floor,
        }

    priced = price_for_gift(name, attributes)
    price = max(int(priced["price"]), int(floor or 0), 1)
    priced["price"] = price
    priced["floor"] = int(floor or 0)
    return {
        "name": priced["name"],
        "attributes": attributes,
        "priced": priced,
        "comment": getattr(info, "text", None),
        "extra": {key: value for key, value in extra.items() if value is not None},
    }


async def _claim_gift_payment(
    *,
    code: str,
    gift_name: str,
    attributes: list[dict],
    priced: dict,
    extra: dict,
    stars: int,
    sender_id: int | None,
    message_id: int | None,
) -> tuple[int, int] | None:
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


@dp.message(F.gift | F.unique_gift)
async def on_gift_payment(message: Message, bot: Bot) -> None:
    """NFT gift payment: user sends a gift to the bot with ``#CODE`` comment."""
    if message.from_user is None:
        return

    described = _describe_gift(message)
    texts = [described["comment"], message.text, message.caption]
    code = None
    for text in texts:
        if not text:
            continue
        match = PAYMENT_CODE_RE.search(str(text))
        if match:
            code = match.group(1).upper()
            break

    chat_id = message.chat.id
    if code is None:
        logger.info("gift without payment code ignored: chat=%s gift=%s", chat_id, described["name"])
        return

    try:
        claimed = await _claim_gift_payment(
            code=code,
            gift_name=described["name"],
            attributes=described["attributes"],
            priced=described["priced"],
            extra=described["extra"],
            stars=int(described["priced"]["price"]),
            sender_id=message.from_user.id,
            message_id=message.message_id,
        )
    except Exception:
        logger.exception("failed to claim payment code %s", code)
        return

    gift_name = described["name"]
    stars = int(described["priced"]["price"])
    if claimed is None:
        logger.warning(
            "payment code %s not found or already used (gift=%s sender=%s)",
            code, gift_name, message.from_user.id,
        )
        await safe_answer(message, "❌ Код не найден или уже использован. Сгенерируйте новый в приложении.")
        return

    user_id, _ = claimed
    logger.info("payment code %s claimed: user=%s gift=%s stars=%s", code, user_id, gift_name, stars)
    await safe_answer(message, f"✅ Код {code} принят. {stars} ⭐ зачислены игроку.")
    try:
        await safe_send(bot, user_id, f"✅ Платёж получен: {gift_name}\nЗачислено {stars} ⭐ на баланс Jackpot Casino.")
    except Exception:
        logger.warning("could not DM user %s about payment %s", user_id, code, exc_info=True)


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


async def admin_chance_change(admin_id: int, target_id: int, mode: str, value: float | None = None) -> float | None:
    async with SessionLocal() as db:
        user = await db.get(User, target_id)
        if user is None:
            return None
        current = float(user.win_chance_mod)
        if value is not None:
            updated = value
        elif mode == "reset":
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
    await safe_answer(message, "Введите ID пользователя:")


async def parse_id(message: Message, state: FSMContext, next_state: State) -> int | None:
    try:
        target_id = int(message.text.strip())
    except (ValueError, AttributeError):
        await safe_answer(message, "Нужен числовой ID. Попробуйте ещё раз:")
        return None
    await state.update_data(target_id=target_id)
    await state.set_state(next_state)
    return target_id


@dp.message(Command("admin"))
async def cmd_admin(message: Message, state: FSMContext) -> None:
    if message.from_user is None or not is_admin(message.from_user.id):
        await safe_answer(message, "У вас нет прав")
        return
    await state.clear()
    await safe_answer(message, "Админ-панель Jackpot Casino", reply_markup=admin_keyboard())
    logger.info("admin panel opened by %s", message.from_user.id)


@dp.message(F.text == "Отмена")
async def admin_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await safe_answer(message, "Отменено", reply_markup=ReplyKeyboardRemove())


@dp.message(F.text == "Выдать звезды")
async def admin_grant_start(message: Message, state: FSMContext) -> None:
    if message.from_user is None or not is_admin(message.from_user.id):
        await safe_answer(message, "У вас нет прав")
        return
    await ask_id(message, state, AdminStates.grant_id)


@dp.message(F.text == "Забрать звезды")
async def admin_take_start(message: Message, state: FSMContext) -> None:
    if message.from_user is None or not is_admin(message.from_user.id):
        await safe_answer(message, "У вас нет прав")
        return
    await ask_id(message, state, AdminStates.take_id)


@dp.message(AdminStates.grant_id)
async def admin_grant_id(message: Message, state: FSMContext) -> None:
    if await parse_id(message, state, AdminStates.grant_amount) is not None:
        await safe_answer(message, "Введите сумму к начислению:")


@dp.message(AdminStates.take_id)
async def admin_take_id(message: Message, state: FSMContext) -> None:
    if await parse_id(message, state, AdminStates.take_amount) is not None:
        await safe_answer(message, "Введите сумму к списанию:")


@dp.message(AdminStates.grant_amount)
async def admin_grant_amount(message: Message, state: FSMContext) -> None:
    if message.from_user is None:
        return
    try:
        amount = int(message.text.strip())
        if amount <= 0:
            raise ValueError
    except (ValueError, AttributeError):
        await safe_answer(message, "Нужна положительная сумма:")
        return
    target_id = int((await state.get_data()).get("target_id", 0))
    balance = await admin_balance_change(message.from_user.id, target_id, amount, "grant")
    if balance is None:
        await safe_answer(message, "Пользователь не найден")
    else:
        await safe_answer(message, f"Начислено {amount} ⭐. Баланс пользователя {target_id}: {balance} ⭐")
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
        await safe_answer(message, "Нужна положительная сумма:")
        return
    target_id = int((await state.get_data()).get("target_id", 0))
    balance = await admin_balance_change(message.from_user.id, target_id, -amount, "take")
    if balance is None:
        await safe_answer(message, "Пользователь не найден или недостаточно звёзд")
    else:
        await safe_answer(message, f"Списано {amount} ⭐. Баланс пользователя {target_id}: {balance} ⭐")
    await state.clear()


@dp.message(F.text == "Изменить шанс")
async def admin_chance_start(message: Message, state: FSMContext) -> None:
    if message.from_user is None or not is_admin(message.from_user.id):
        await safe_answer(message, "У вас нет прав")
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
            await safe_answer(message, "Пользователь не найден")
            await state.clear()
            return
        current = round(float(user.win_chance_mod), 1)
    await safe_answer(
        message,
        f"ID {target_id} · текущий шанс: {current}% (1.5 = обычные шансы игры). Выберите действие:",
        reply_markup=chance_keyboard(),
    )


@dp.callback_query(F.data.startswith("chance:"))
async def admin_chance_button(callback: CallbackQuery, state: FSMContext) -> None:
    if callback.from_user is None or not is_admin(callback.from_user.id):
        await safe_answer(callback, "У вас нет прав", show_alert=True)
        return
    target_id = int((await state.get_data()).get("target_id", 0))
    mode = callback.data.split(":", 1)[1]
    if mode == "custom":
        await state.set_state(AdminStates.chance_value)
        if callback.message is not None:
            await safe_answer(callback.message, "Введите шанс от 0 до 100 (1.5 = обычные шансы):")
        return
    updated = await admin_chance_change(callback.from_user.id, target_id, mode)
    if updated is None:
        await safe_answer(callback, "Пользователь не найден", show_alert=True)
        return
    await safe_answer(callback, f"Шанс {updated}%")
    if callback.message:
        await callback.message.edit_text(f"ID {target_id} · текущий шанс: {updated}%")
    await state.clear()


@dp.message(AdminStates.chance_value)
async def admin_chance_value(message: Message, state: FSMContext) -> None:
    if message.from_user is None or not is_admin(message.from_user.id):
        await safe_answer(message, "У вас нет прав")
        await state.clear()
        return
    try:
        value = round(float(str(message.text).strip().replace(",", ".")), 1)
        if not 0.0 <= value <= 100.0:
            raise ValueError
    except (ValueError, AttributeError):
        await safe_answer(message, "Нужно число от 0 до 100. Попробуйте ещё раз:")
        return
    target_id = int((await state.get_data()).get("target_id", 0))
    updated = await admin_chance_change(message.from_user.id, target_id, "", value=value)
    if updated is None:
        await safe_answer(message, "Пользователь не найден")
    else:
        await safe_answer(message, f"Шанс пользователя {target_id} установлен: {updated}%")
    await state.clear()


@dp.message(F.text == "Сделать рассылку")
async def admin_broadcast_start(message: Message, state: FSMContext) -> None:
    if message.from_user is None or not is_admin(message.from_user.id):
        await safe_answer(message, "У вас нет прав")
        return
    await state.set_state(AdminStates.broadcast_text)
    await safe_answer(message, "Введите текст рассылки:")


@dp.message(AdminStates.broadcast_text)
async def admin_broadcast_send(message: Message, bot: Bot, state: FSMContext) -> None:
    if message.from_user is None or not is_admin(message.from_user.id):
        await safe_answer(message, "У вас нет прав")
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
    await safe_answer(message, f"Рассылка отправлена: {sent} из {len(user_ids)}")
    await state.clear()


@dp.callback_query(F.data.startswith("wd_paid:"))
async def withdrawal_paid(callback: CallbackQuery) -> None:
    if callback.from_user is None or not is_admin(callback.from_user.id):
        await safe_answer(callback, "У вас нет прав", show_alert=True)
        return
    try:
        withdrawal_id = int(callback.data.split(":", 1)[1])
    except (ValueError, IndexError):
        await safe_answer(callback, "Некорректный ID заявки", show_alert=True)
        return

    async with SessionLocal() as db:
        withdrawal = await db.get(Withdrawal, withdrawal_id)
        if withdrawal is None:
            await safe_answer(callback, "Заявка не найдена", show_alert=True)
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
    await safe_answer(callback, "Выплачено")
    if callback.message:
        await callback.message.edit_reply_markup(reply_markup=None)


async def main() -> None:
    if not BOT_TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN не задан")
    await init_db()
    me = await bot.get_me()
    logger.info("Подключился к аккаунту @%s\nID - %s", getattr(me, "username", None), getattr(me, "id", None))
    logger.info("Jackpot Casino bot polling via %s", BOT_API_BASE)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
