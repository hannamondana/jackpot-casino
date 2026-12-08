"""Concurrency check: parallel bets must not double-spend the balance."""

from __future__ import annotations

import asyncio
import os
from pathlib import Path

DB_PATH = Path("./test_race.db")
if DB_PATH.exists():
    DB_PATH.unlink()

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_race.db"
os.environ["DEV_BYPASS_TOKEN"] = "test-dev-token"
os.environ["TELEGRAM_BOT_TOKEN"] = "12345:test-bot-token"
os.environ["NODE_ENV"] = "development"
os.environ.pop("VERCEL", None)

import httpx  # noqa: E402

from app.main import app  # noqa: E402

DEV = {"X-Dev-Token": "test-dev-token", "X-Dev-User-Id": "1"}
ADMIN = {"X-Dev-Token": "test-dev-token", "X-Dev-User-Id": "87"}


async def main() -> None:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://t") as client:
        async with app.router.lifespan_context(app):
            await client.get("/api/me", headers=DEV)  # create user 1
            grant = await client.post(
                "/api/admin/grant", headers=ADMIN, json={"user_id": 1, "amount": 100}
            )
            assert grant.status_code == 200, grant.text

            results = await asyncio.gather(
                *(
                    client.post(
                        "/api/games/mines",
                        headers=DEV,
                        json={"bet": 100, "mines": 3},
                    )
                    for _ in range(20)
                ),
                return_exceptions=True,
            )
            ok = [r for r in results if getattr(r, "status_code", 0) == 200]
            fails = [r for r in results if getattr(r, "status_code", 0) != 200]
            print(f"mines: {len(ok)} accepted, {len(fails)} rejected")
            for r in fails[:5]:
                print("  reject:", getattr(r, "status_code", r), getattr(r, "text", "")[:80])

            me = await client.get("/api/me", headers=DEV)
            balance = me.json()["balance"]
            print("final balance:", balance)
            assert len(ok) == 1, f"DUPLICATE SPEND: {len(ok)} bets accepted for 100 stars"
            assert balance == 0, f"balance mismatch: {balance}"

            # withdrawal race: balance 2500, five concurrent 2500 withdrawals
            await client.post("/api/admin/grant", headers=ADMIN, json={"user_id": 1, "amount": 2500})
            results = await asyncio.gather(
                *(
                    client.post("/api/wallet/withdraw", headers=DEV, json={"amount": 2500})
                    for _ in range(5)
                ),
                return_exceptions=True,
            )
            ok = [r for r in results if getattr(r, "status_code", 0) == 200]
            me = await client.get("/api/me", headers=DEV)
            balance = me.json()["balance"]
            print(f"withdraw: {len(ok)} accepted, balance={balance}")
            assert len(ok) == 1, f"DOUBLE WITHDRAW: {len(ok)} payouts for 2500 stars"
            assert balance == 0, f"balance mismatch: {balance}"

            # instant-settlement race: wallet must stay consistent (no lost updates)
            await client.post("/api/admin/grant", headers=ADMIN, json={"user_id": 1, "amount": 600})
            results = await asyncio.gather(
                *(
                    client.post("/api/games/plinko", headers=DEV, json={"bet": 500, "rows": 12})
                    for _ in range(10)
                ),
                return_exceptions=True,
            )
            ok = [r for r in results if getattr(r, "status_code", 0) == 200]
            payouts = sum(r.json()["payout"] for r in ok)
            me = await client.get("/api/me", headers=DEV)
            balance = me.json()["balance"]
            expected = 600 - 500 * len(ok) + payouts
            print(f"plinko: {len(ok)} accepted, balance={balance}, expected={expected}")
            assert balance == expected, f"wallet drift: {balance} != {expected}"

    print("RACE CHECK PASSED")


asyncio.run(main())

from app.database import engine  # noqa: E402

asyncio.run(engine.dispose())
if DB_PATH.exists():
    DB_PATH.unlink()
