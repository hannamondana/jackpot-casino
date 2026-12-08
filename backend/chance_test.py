"""Win-chance rigging test: win_chance_mod pins each game's outcome.

Run from backend/:
    .venv\\Scripts\\python.exe chance_test.py
"""

from __future__ import annotations

import os
from pathlib import Path

DB_PATH = Path("./test_chance.db")
if DB_PATH.exists():
    DB_PATH.unlink()

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_chance.db"
os.environ["DEV_BYPASS_TOKEN"] = "test-dev-token"
os.environ["TELEGRAM_BOT_TOKEN"] = "12345:test-bot-token"
os.environ["CASES_ENABLED"] = "1"
os.environ["UPGRADE_ENABLED"] = "1"
os.environ.pop("VERCEL", None)
os.environ["NODE_ENV"] = "development"

from fastapi.testclient import TestClient  # noqa: E402

import app.api.admin as admin_module  # noqa: E402
import app.api.users as users_module  # noqa: E402
from app.main import app  # noqa: E402


async def fake_send_message(*args, **kwargs) -> bool:
    return True


async def fake_notify_admins(*args, **kwargs) -> bool:
    return True


async def fake_send_invoice(chat_id: int, amount: int, payload: str) -> bool:
    return True


admin_module.send_message = fake_send_message
users_module.notify_admins = fake_notify_admins
users_module.send_stars_invoice = fake_send_invoice

DEV = {"X-Dev-Token": "test-dev-token", "X-Dev-User-Id": "1"}
ADMIN = {"X-Dev-Token": "test-dev-token", "X-Dev-User-Id": "87"}

client = TestClient(app)
client.__enter__()  # run lifespan: create tables
failures: list[str] = []


def check(condition: bool, message: str) -> None:
    if condition:
        print(f"  ok  {message}")
    else:
        failures.append(message)
        print(f" FAIL {message}")


def set_chance(value: float) -> None:
    r = client.post("/api/admin/winchance", headers=ADMIN, json={"user_id": 1, "value": value})
    assert r.status_code == 200, r.text


client.get("/api/me", headers=DEV)  # create user
client.post("/api/admin/grant", headers=ADMIN, json={"user_id": 1, "amount": 100_000})

print("== chance 0: nothing may win ==")
set_chance(0)
slots = [client.post("/api/games/slots", headers=DEV, json={"bet": 10}) for _ in range(8)]
check(all(r.status_code == 200 and r.json()["win"] is False and r.json()["payout"] == 0 for r in slots), "slots @0 all lose")
plinko = [client.post("/api/games/plinko", headers=DEV, json={"bet": 10, "rows": 12}) for _ in range(8)]
check(all(r.json()["multiplier"] == 0.5 for r in plinko), "plinko @0 always 0.5x")
mines = client.post("/api/games/mines", headers=DEV, json={"bet": 10, "mines": 3})
rev = client.post("/api/games/mines/reveal", headers=DEV, json={"round_id": mines.json()["round_id"], "index": 0})
check(rev.json()["safe"] is False and rev.json()["game_over"] is True, "mines @0 first reveal always mine")
crash = client.post("/api/games/crash", headers=DEV, json={"bet": 10})
check(crash.json()["crash_point"] == 1.0, "crash @0 busts at x1.00")
up = client.post("/api/games/upgrade", headers=DEV, json={"source": "minecraft-block-CiRkSOs6", "target": "telegram-gift-sticker-1-B0bPyv5m"})
check(up.json()["won"] is False and up.json()["payout"] == 0, "upgrade @0 always loses")

print("== chance 100: everything wins ==")
set_chance(100)
slots = [client.post("/api/games/slots", headers=DEV, json={"bet": 10}) for _ in range(8)]
check(all(r.json()["win"] is True and r.json()["payout"] > 0 for r in slots), "slots @100 all win")
plinko = [client.post("/api/games/plinko", headers=DEV, json={"bet": 10, "rows": 12}) for _ in range(8)]
check(all(r.json()["multiplier"] > 1.0 for r in plinko), "plinko @100 always >1x")
up = client.post("/api/games/upgrade", headers=DEV, json={"source": "minecraft-block-CiRkSOs6", "target": "telegram-gift-sticker-1-B0bPyv5m"})
check(up.json()["won"] is True and up.json()["payout"] == 55, "upgrade @100 always wins")

print("== chance 50: roughly half ==")
set_chance(50)
wins = 0
for _ in range(40):
    r = client.post("/api/games/slots", headers=DEV, json={"bet": 10})
    wins += int(r.json()["win"])
check(15 <= wins <= 25, f"slots @50 win rate sane ({wins}/40)")

print("== reset -> natural odds ==")
client.post("/api/admin/winchance", headers=ADMIN, json={"user_id": 1, "reset": True})
for path, payload in [
    ("/api/games/slots", {"bet": 10}),
    ("/api/games/plinko", {"bet": 10, "rows": 12}),
    ("/api/games/crash", {"bet": 10}),
]:
    r = client.post(path, headers=DEV, json=payload)
    check(r.status_code == 200, f"{path} works at default chance")

print()
if failures:
    print(f"{len(failures)} CHECK(S) FAILED")
    raise SystemExit(1)
print("ALL CHANCE CHECKS PASSED")
