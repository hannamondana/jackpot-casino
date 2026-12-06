"""Async SQLAlchemy engine, session factory and schema bootstrap."""

from __future__ import annotations

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import DATABASE_URL


class Base(DeclarativeBase):
    pass


engine = create_async_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with SessionLocal() as session:
        yield session


async def init_db() -> None:
    # Import models before create_all so metadata is populated.
    from app import models  # noqa: F401
    from sqlalchemy import text

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

        # create_all creates new tables but never alters existing ones.
        # Keep the local SQLite dev database in sync with the models.
        if engine.dialect.name == "sqlite":
            result = await connection.execute(text("PRAGMA table_info(users)"))
            columns = {row[1] for row in result.fetchall()}
            if "win_chance_mod" not in columns:
                await connection.execute(
                    text("ALTER TABLE users ADD COLUMN win_chance_mod FLOAT DEFAULT 1.5 NOT NULL")
                )
            for column in ("wager_required", "wager_current"):
                if column not in columns:
                    await connection.execute(
                        text(f"ALTER TABLE users ADD COLUMN {column} INTEGER DEFAULT 0 NOT NULL")
                    )
