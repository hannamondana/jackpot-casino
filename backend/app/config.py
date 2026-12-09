"""Runtime configuration for Jackpot Casino."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

VERCEL = bool(os.getenv("VERCEL"))
NODE_ENV = os.getenv("NODE_ENV", "").lower()
PRODUCTION = VERCEL or NODE_ENV == "production"

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./jackpot.db")

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
BOT_API_BASE = os.getenv("TELEGRAM_API_BASE", "https://api.netgram.su")
WEBAPP_URL = os.getenv("WEBAPP_URL", "https://example.com/")

DEV_BYPASS_TOKEN = os.getenv(
    "DEV_BYPASS_TOKEN",
    "" if PRODUCTION else "dev-bypass-token",
)
INIT_DATA_TTL = int(os.getenv("INIT_DATA_TTL", "86400"))

ADMIN_IDS = frozenset({87, 332})
MAX_BET = 10000
MIN_DEPOSIT = 300
MAX_DEPOSIT = 5000
CASE_COOLDOWN_SECONDS = int(os.getenv("CASE_COOLDOWN_SECONDS", "10"))
CASES_ENABLED = os.getenv("CASES_ENABLED", "1") == "1"
UPGRADE_ENABLED = os.getenv("UPGRADE_ENABLED", "0") == "1"

# Username of the casino bot that receives NFT gift payments (@jackpotcas).
CASINO_BOT_USERNAME = os.getenv("CASINO_BOT_USERNAME", "jackpotcas")

# NFT gift payments are sent to a regular NetGram *account* (not a bot).
# The casino bot polls getUserGifts for this account via the Bot API.
GIFT_ACCOUNT_USERNAME = os.getenv("GIFT_ACCOUNT_USERNAME", "jackpotcas")
GIFT_ACCOUNT_ID = int(os.getenv("GIFT_ACCOUNT_ID", "0") or 0)
GIFT_POLL_SECONDS = int(os.getenv("GIFT_POLL_SECONDS", "20"))

# NetGram Login Widget bot username shown on the web gate.
NETGRAM_LOGIN_BOT = os.getenv("NETGRAM_LOGIN_BOT", "jackpotcas")
MINE_ROUND_TTL = 3600.0
CRASH_ROUND_TTL = 3600.0

CRASH_GROWTH = 0.16
CRASH_EDGE = 0.03
CRASH_MAX = 250.0


def is_dev_bypass_enabled() -> bool:
    """Dev token only exists outside production builds."""
    return bool(DEV_BYPASS_TOKEN) and not PRODUCTION
