"""FastAPI dependencies: identity, user row, admin gate."""

from __future__ import annotations

from fastapi import Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import ADMIN_IDS
from app.database import get_session
from app.models import User
from app.security import Identity, get_identity


async def get_current_user(
    identity: Identity = Depends(get_identity),
    session: AsyncSession = Depends(get_session),
) -> User:
    user = await session.get(User, identity.id)
    if user is None:
        user = User(
            id=identity.id,
            first_name=identity.first_name,
            last_name=identity.last_name,
            username=identity.username,
            photo_url=identity.photo_url,
            balance=0,
            max_win=0,
        )
        session.add(user)
    else:
        changed = False
        for field in ("first_name", "last_name", "username", "photo_url"):
            value = getattr(identity, field)
            if value is not None and getattr(user, field) != value:
                setattr(user, field, value)
                changed = True
        if changed:
            session.add(user)
    await session.commit()
    await session.refresh(user)
    return user


async def require_admin(identity: Identity = Depends(get_identity)) -> Identity:
    if identity.id not in ADMIN_IDS:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Доступ только для администраторов")
    return identity


def ensure_not_banned(user: User) -> None:
    if user.is_banned:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Аккаунт заблокирован")
