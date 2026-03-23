"""Data-access layer for BorrowRecord entities."""

import uuid

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.borrow import BorrowRecord


class BorrowRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_active_borrow(
        self, user_id: uuid.UUID, book_id: uuid.UUID
    ) -> BorrowRecord | None:
        stmt = select(BorrowRecord).where(
            and_(
                BorrowRecord.user_id == user_id,
                BorrowRecord.book_id == book_id,
                BorrowRecord.status == "borrowed",
            )
        )
        result = await self._db.execute(stmt)
        return result.scalar_one_or_none()

    async def has_ever_borrowed(
        self, user_id: uuid.UUID, book_id: uuid.UUID
    ) -> bool:
        stmt = select(BorrowRecord).where(
            and_(
                BorrowRecord.user_id == user_id,
                BorrowRecord.book_id == book_id,
            )
        )
        result = await self._db.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def get_user_history(self, user_id: uuid.UUID) -> list[BorrowRecord]:
        stmt = (
            select(BorrowRecord)
            .where(BorrowRecord.user_id == user_id)
            .order_by(BorrowRecord.borrowed_at.desc())
        )
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def create(self, record: BorrowRecord) -> BorrowRecord:
        self._db.add(record)
        await self._db.flush()
        await self._db.refresh(record)
        return record

    async def update(self, record: BorrowRecord) -> BorrowRecord:
        await self._db.flush()
        await self._db.refresh(record)
        return record
