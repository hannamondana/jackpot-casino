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
bot = Bot(token=BOT_TOKEN, session=session)

class AdminStates(StatesGroup):
    grant_id = State()
    grant_amount = State()
    take_id = State()
    take_amount = State()
    chance_id = State()
    broadcast_text = State()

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
            ]
        ]
    )

async def safe_answer(target, text: str, **kwargs):
    for _ in range(6):
        try:
            return await target.answer(text, **kwargs)
        except TelegramRetryAfter as e:
            await asyncio.sleep(e.retry_after + 0.2)
    return None

async def safe_send(chat_id: int, text: str, **kwargs):
    for _ in range(6):
        try:
            return await bot.send_message(chat_id=chat_id, text=text, **kwargs)
        except TelegramRetryAfter as e:
            await asyncio.sleep(e.retry_after + 0.2)
    return None

async def upsert_user(telegram_user, referral_id: int | None = None) -> tuple[User, bool, int | None]:
    for attempt in range(3):
        async with SessionLocal() as db:
            try:
                user = await db.get(User, telegram_user.id)
                is_new = user is None
                inviter_rewarded = None

                if user is None:
                    user = User(
                        id=telegram_user.id,
                        first_name=telegram_user.first_name,
                        last_name=telegram_user.last_name,
                        username=telegram_user.username,
                        balance=0,
                        max_win=0,
                        referred_by=referral_id,
                    )
                    db.add(user)
                else:
                    user.first_name = telegram_user.first_name
                    user.last_name = telegram_user.last_name
                    user.username = telegram_user.username
                    if user.referred_by is None and referral_id is not None:
                        user.referred_by = referral_id

                if is_new and referral_id is not None and referral_id != telegram_user.id:
                    inviter = await db.get(User, referral_id)
                    if inviter is not None and not inviter.is_banned:
                        inviter.balance = int(inviter.balance) + REFERRAL_REWARD
                        db.add(Bet(user_id=inviter.id, game="referral", wager=0, multiplier=0.0, payout=REFERRAL_REWARD, prize="Реферал", detail={"invited_id": telegram_user.id}))
                        inviter_rewarded = inviter.id

                await db.commit()
                await db.refresh(user)
                return user, is_new, inviter_rewarded
            except IntegrityError:
                await db.rollback()
                await asyncio.sleep(0.1 * (attempt + 1))
    return None, False, None

@dp.message(CommandStart())
async def on_start(message: Message, command: CommandObject) -> None:
    if message.from_user is None:
        return
    referral_id = None
    if command.args:
        match = REFERRAL_RE.fullmatch(command.args.strip())
        if match:
            referral_id = int(match.group(1))

    await upsert_user(message.from_user, referral_id)
    await safe_answer(message, "👋 ДОБРО ПОЖАЛОВАТЬ В <b>JACKPOT CASINO</b> 🎰", reply_markup=play_keyboard(), parse_mode="HTML")

@dp.pre_checkout_query()
async def on_pre_checkout(query: PreCheckoutQuery) -> None:
    await query.answer(ok=True)

@dp.message(F.successful_payment)
async def on_successful_payment(message: Message) -> None:
    payment = message.successful_payment
    if payment is None or message.from_user is None:
        return

    stars = int(payment.total_amount)
    async with SessionLocal() as db:
        user = await db.get(User, message.from_user.id)
        if user is None:
            user = User(id=message.from_user.id, first_name=message.from_user.first_name, balance=0, max_win=0)
            db.add(user)
            await db.flush()
        user.balance = int(user.balance) + stars
        db.add(Bet(user_id=user.id, game="deposit", wager=0, multiplier=0.0, payout=stars, prize="Telegram Stars", detail={"charge_id": payment.telegram_payment_charge_id}))
        await db.commit()
        balance = user.balance

    await safe_answer(message, f"Пополнение на {stars} ★ прошло.\nБаланс: {balance} ★\n\nУдачи за столами.", reply_markup=play_keyboard())

def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS

async def admin_balance_change(admin_id: int, target_id: int, delta: int, action: str) -> int | None:
    async with SessionLocal() as db:
        user = await db.get(User, target_id)
        if user is None: return None
        if delta < 0 and int(user.balance) < -delta: return None
        user.balance = int(user.balance) + delta
        admin_log(db, admin_id, action, target_id, {"delta": delta})
        await db.commit()
        await db.refresh(user)
        balance = int(user.balance)
    return balance

async def admin_chance_change(admin_id: int, target_id: int, mode: str) -> float | None:
    async with SessionLocal() as db:
        user = await db.get(User, target_id)
        if user is None: return None
        current = float(user.win_chance_mod or 1.5)
        if mode == "reset": updated = 1.5
        elif mode == "+": updated = current + 0.5
        else: updated = current - 0.5
        updated = round(max(0.0, min(100.0, updated)), 1)
        user.win_chance_mod = updated
        admin_log(db, admin_id, "winchance", target_id, {"from": current, "to": updated, "mode": mode})
        await db.commit()
    return updated

async def ask_id(message: Message, state: FSMContext, next_state: State) -> None:
    await state.set_state(next_state)
    await safe_answer(message, "Введите ID пользователя:")

async def parse_id(message: Message, state: FSMContext, next_state: State) -> int | None:
    try: target_id = int(message.text.strip())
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
    await safe_answer(message, "Админ-панель JACKPOT CASINO", reply_markup=admin_keyboard())

@dp.message(F.text == "Отмена")
async def admin_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await safe_answer(message, "Отменено", reply_markup=ReplyKeyboardRemove())

@dp.message(F.text == "Выдать звезды")
async def admin_grant_start(message: Message, state: FSMContext) -> None:
    if message.from_user is None or not is_admin(message.from_user.id): return
    await ask_id(message, state, AdminStates.grant_id)

@dp.message(F.text == "Забрать звезды")
async def admin_take_start(message: Message, state: FSMContext) -> None:
    if message.from_user is None or not is_admin(message.from_user.id): return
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
    if message.from_user is None: return
    try:
        amount = int(message.text.strip())
        if amount <= 0: raise ValueError
    except (ValueError, AttributeError):
        await safe_answer(message, "Нужна положительная сумма:")
        return
    target_id = int((await state.get_data()).get("target_id", 0))
    balance = await admin_balance_change(message.from_user.id, target_id, amount, "grant")
    if balance is None: await safe_answer(message, "Пользователь не найден")
    else: await safe_answer(message, f"Начислено {amount} ★. Баланс: {balance} ★")
    await state.clear()

@dp.message(AdminStates.take_amount)
async def admin_take_amount(message: Message, state: FSMContext) -> None:
    if message.from_user is None: return
    try:
        amount = int(message.text.strip())
        if amount <= 0: raise ValueError
    except (ValueError, AttributeError):
        await safe_answer(message, "Нужна положительная сумма:")
        return
    target_id = int((await state.get_data()).get("target_id", 0))
    balance = await admin_balance_change(message.from_user.id, target_id, -amount, "take")
    if balance is None: await safe_answer(message, "Пользователь не найден или недостаточно звёзд")
    else: await safe_answer(message, f"Списано {amount} ★. Баланс: {balance} ★")
    await state.clear()

@dp.message(F.text == "Изменить шанс")
async def admin_chance_start(message: Message, state: FSMContext) -> None:
    if message.from_user is None or not is_admin(message.from_user.id): return
    await ask_id(message, state, AdminStates.chance_id)

@dp.message(AdminStates.chance_id)
async def admin_chance_id(message: Message, state: FSMContext) -> None:
    target_id = await parse_id(message, state, AdminStates.chance_id)
    if target_id is None: return
    async with SessionLocal() as db:
        user = await db.get(User, target_id)
        if user is None:
            await safe_answer(message, "Пользователь не найден")
            await state.clear()
            return
        current = round(float(user.win_chance_mod or 1.5), 1)
    await safe_answer(message, f"ID {target_id} · шанс: {current}%. Выберите:", reply_markup=chance_keyboard())

@dp.callback_query(F.data.startswith("chance:"))
async def admin_chance_button(callback: CallbackQuery, state: FSMContext) -> None:
    if callback.from_user is None or not is_admin(callback.from_user.id):
        await callback.answer("У вас нет прав", show_alert=True)
        return
    target_id = int((await state.get_data()).get("target_id", 0))
    mode = callback.data.split(":", 1)[1]
    updated = await admin_chance_change(callback.from_user.id, target_id, mode)
    if updated is None:
        await callback.answer("Пользователь не найден", show_alert=True)
        return
    await callback.answer(f"Шанс {updated}%")
    if callback.message:
        await callback.message.edit_text(f"ID {target_id} · шанс: {updated}%")
    await state.clear()

@dp.message(F.text == "Сделать рассылку")
async def admin_broadcast_start(message: Message, state: FSMContext) -> None:
    if message.from_user is None or not is_admin(message.from_user.id): return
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
        admin_log(db, message.from_user.id, "broadcast", None, {"text": text, "total": len(user_ids)})
        await db.commit()

    sent = 0
    for index, user_id in enumerate(user_ids, start=1):
        try:
            await safe_send(user_id, text)
            sent += 1
        except Exception:
            logger.exception("broadcast failed for user=%s", user_id)
        if index % 20 == 0:
            await asyncio.sleep(0.5)

    await safe_answer(message, f"Рассылка отправлена: {sent} из {len(user_ids)}")
    await state.clear()

@dp.error()
async def error_handler(event):
    if isinstance(event.exception, TelegramRetryAfter):
        await asyncio.sleep(event.exception.retry_after + 0.2)
        return True
    logger.exception("Bot error", exc_info=event.exception)
    return True

async def main() -> None:
    if not BOT_TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN не задан")
    await init_db()
    logger.info("JACKPOT CASINO bot polling via %s", BOT_API_BASE)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
