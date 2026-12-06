# JACKPOT CASINO API

FastAPI backend for the JACKPOT CASINO Telegram WebApp. Stack: **Python 3.11,
FastAPI, SQLAlchemy 2.x async, aiogram 3 (NetGram), aiohttp**.

## Layout

```
app/
  main.py           FastAPI app, CORS, lifespan (create tables)
  config.py         env-driven settings, PRODUCTION flag
  database.py       async engine + session factory + init_db
  models.py         User, Bet, Withdrawal, AdminLog
  notify.py         Telegram notification bridge (aiogram + aiohttp)
  security.py       Telegram initData HMAC validation, dev bypass
  dependencies.py   get_current_user, require_admin, ban gate
  services.py       wallet/credit/debit, bet logging, user payloads
  api/games.py      cases, mines, crash, plinko, slots, upgrade
  api/users.py      /api/me, /api/history, Telegram Stars (XTR) invoice, withdrawals
  api/admin.py      /api/admin/* (IDs 87, 332)
  notify.py         Telegram bridge (aiogram + aiohttp)
  api/admin.py      /api/admin/* (IDs 87, 332)
  bot/main.py       aiogram 3 bot on https://api.netgram.su
```

## Run

Root `Dockerfile` builds the Vue bundle with Node 20 and serves it from the
FastAPI container (`FRONTEND_DIR=/app/static`, SPA fallback on any non-API path):

```powershell
docker build -t jackpot-casino .
docker run -p 8000:8000 --env-file backend/.env jackpot-casino
```

Local split setup:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# copy env and edit
Copy-Item .env.example .env
$env:DEV_BYPASS_TOKEN = "dev-bypass-token"
$env:TELEGRAM_BOT_TOKEN = "123456:your-token"

.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
# docs: http://127.0.0.1:8000/docs
```

Bot polling:

```powershell
.\.venv\Scripts\python.exe -m app.bot.main
```

`upsert_user` uses `await db.merge(User(...))` plus an IntegrityError retry loop,
so repeated `/start` calls never hit `UNIQUE constraint failed: users.id`. All
`answer` calls go through `safe_answer` / `safe_send`, which sleep
`TelegramRetryAfter.retry_after` and retry; a global `@dp.error()` handler is a
backstop for the same exception.

`/start` sends `👋 ДОБРО ПОЖАЛОВАТЬ В <b>JACKPOT CASINO</b> 🎰` (HTML) with a
single WebApp button «🎮 Открыть казино» pointing at `WEBAPP_URL`, and upserts
new users with 0 stars. `/admin` shows a reply keyboard for IDs 87/332 only:
grant/take balance (FSM: ID → amount), change win chance (FSM: ID → + / − /
Сброс), broadcast (FSM: text). Everyone else gets «У вас нет прав». The
[Выплачено] callback on a withdrawal marks `Withdrawal.status = paid`. Every
admin action is logged to console and `AdminLog`.

Existing SQLite files get a lightweight `ALTER TABLE` on startup for new
columns; use Alembic for real Postgres schema migrations.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe smoke_test.py
```

The smoke test boots the app on a throwaway SQLite file and covers: dev auth,
admin gate, deposit stub, case + cooldown + admin cooldown reset, freeze gates,
upgrade chance/roll/wallet, mines lose and win paths, history,
crash/plinko/slots, ban/unban, signed initData, tampered initData rejection,
production bypass and production deposit gates.

## Auth and security

- **initData signature.** `validate_init_data` recomputes
  `HMAC_SHA256(secret_key, data_check_string)` with
  `secret_key = HMAC_SHA256(b"WebAppData", bot_token)`, compares in constant
  time, and rejects data older than `INIT_DATA_TTL` (default 24 h) or from the
  future. The user id comes from the signature, never from a query parameter.
- **Dev bypass.** `DEV_BYPASS_TOKEN` + `X-Dev-User-Id` works only while
  `VERCEL` is unset and `NODE_ENV != production`. On production builds the token
  is ignored and a signed initData is required.
- **Admin.** `/api/admin/*` is limited to Telegram IDs **87** and **332**
  (`ADMIN_IDS`). Admins can grant/withdraw balance, ban/unban, and reset the
  case cooldown. Admins cannot ban each other.
- **Wallet.** Game endpoints debit on round start and credit on settlement
  inside a single transaction. `max_win` tracks game payouts only — deposits,
  referrals and admin grants never raise it.
- **Limits.** `MAX_BET = 2000`, `MIN_DEPOSIT = 300`, `MAX_DEPOSIT = 5000`,
  case cooldown `CASE_COOLDOWN_SECONDS = 10`.
- **Frozen surfaces.** `CASES_ENABLED` and `UPGRADE_ENABLED` default to `0`.
  Both endpoints answer `503 {"detail":"ВРЕМЕННО НЕ РАБОТАЕТ"}` until the flags
  are set to `1`; the UI shows the same message on the action button.
- **Upgrade.** `POST /api/games/upgrade` takes `{source, target}` art keys from
  the 18-piece `GIFT_CATALOG`, computes `chance_bp = source/target × 9500`,
  rolls `0..9999`, stakes the source value and pays the target value on a win.
- **Randomness.** `secrets` only. Case prizes, mine layout, crash point, plinko
  path and slot reels are generated server-side.

## Cases

| id | price | prizes |
|---|---|---|
| `bear-ring` | 160 | 70% Мишка / 30% Алмаз (кольцо) |
| `heart-diamond` | 160 | 75% Сердце / 25% Алмаз |
| `bear-cup` | 180 | 75% Мишка / 25% Кубок |
| `virus-outbreak` | 250 | 8 призов, от Антивируса до Кубка |
| `minecraft-cave` | 300 | 8 призов, от Блока до Кубка |
| `telegram-gifts` | 500 | 9 призов, стикеры и подарки |
| `diamond-vault` | 1000 | 9 призов, VIP-таблица |

All 18 gift animations from `cases/json` are represented. Case and upgrade
surfaces are parked behind their flags; the catalogue still lists them.

## Notes

- Case/mines/crash round state lives in memory with a TTL. Move it to Redis for
  a multi-worker deployment.
- The `POST /api/wallet/deposit` stub credits stars for local testing and is
  hard-disabled when `VERCEL` is set or `NODE_ENV=production`.
- Ticket lists a 5000★ deposit preset and a "максимум 3 тысячи" warning. The
  custom amount is capped at 3000; the 5000 preset is treated as a separate pack
  and the warning text is shown verbatim.
