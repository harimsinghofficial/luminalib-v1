"""Data-access layer for Review entities."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.review import Review


class ReviewRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_by_book(self, book_id: uuid.UUID) -> list[Review]:
        stmt = (
            select(Review)
            .where(Review.book_id == book_id)
            .order_by(Review.created_at.desc())
        )
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def get_average_rating(self, book_id: uuid.UUID) -> float | None:
        stmt = select(func.avg(Review.rating)).where(Review.book_id == book_id)
        result = await self._db.execute(stmt)
        return result.scalar()

    async def get_review_count(self, book_id: uuid.UUID) -> int:
        stmt = (
            select(func.count()).select_from(Review).where(Review.book_id == book_id)
        )
        result = await self._db.execute(stmt)
        return result.scalar() or 0

    async def create(self, review: Review) -> Review:
        self._db.add(review)
        await self._db.flush()
        await self._db.refresh(review)
        return review
