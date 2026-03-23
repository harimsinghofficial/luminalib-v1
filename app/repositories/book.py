"""Data-access layer for Book entities."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.book import Book


class BookRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_by_id(self, book_id: uuid.UUID) -> Book | None:
        return await self._db.get(Book, book_id)

    async def list_books(
        self, page: int = 1, page_size: int = 20
    ) -> tuple[list[Book], int]:
        # Total count
        count_stmt = select(func.count()).select_from(Book)
        total = (await self._db.execute(count_stmt)).scalar() or 0

        # Paginated results
        offset = (page - 1) * page_size
        stmt = (
            select(Book)
            .order_by(Book.created_at.desc())
            .offset(offset)
            .limit(page_size)
        )
        result = await self._db.execute(stmt)
        books = list(result.scalars().all())
        return books, total

    async def get_all(self) -> list[Book]:
        stmt = select(Book).order_by(Book.created_at.desc())
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def create(self, book: Book) -> Book:
        self._db.add(book)
        await self._db.flush()
        await self._db.refresh(book)
        return book

    async def update(self, book: Book) -> Book:
        await self._db.flush()
        await self._db.refresh(book)
        return book

    async def delete(self, book: Book) -> None:
        await self._db.delete(book)
        await self._db.flush()
