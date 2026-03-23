"""Data-access layer for UserPreference entities."""

import uuid

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.preference import UserPreference


class PreferenceRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_user_preferences(
        self, user_id: uuid.UUID
    ) -> list[UserPreference]:
        stmt = (
            select(UserPreference)
            .where(UserPreference.user_id == user_id)
            .order_by(UserPreference.weight.desc())
        )
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def upsert(
        self,
        user_id: uuid.UUID,
        source: str,
        category: str,
        value: str,
        weight: float = 1.0,
    ) -> UserPreference:
        """Create or update a preference entry."""
        stmt = select(UserPreference).where(
            and_(
                UserPreference.user_id == user_id,
                UserPreference.source == source,
                UserPreference.category == category,
                UserPreference.value == value,
            )
        )
        result = await self._db.execute(stmt)
        pref = result.scalar_one_or_none()

        if pref:
            pref.weight = min(pref.weight + weight, 5.0)  # cap at 5.0
        else:
            pref = UserPreference(
                user_id=user_id,
                source=source,
                category=category,
                value=value,
                weight=weight,
            )
            self._db.add(pref)

        await self._db.flush()
        await self._db.refresh(pref)
        return pref

    async def delete_user_preferences(self, user_id: uuid.UUID) -> None:
        prefs = await self.get_user_preferences(user_id)
        for p in prefs:
            await self._db.delete(p)
        await self._db.flush()
