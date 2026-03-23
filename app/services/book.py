"""Book service — CRUD, file upload, borrow / return, async summarization."""

import logging
import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.interfaces.llm import LLMProvider
from app.core.interfaces.storage import StorageProvider
from app.models.book import Book
from app.models.borrow import BorrowRecord
from app.repositories.book import BookRepository
from app.repositories.borrow import BorrowRepository
from app.repositories.preference import PreferenceRepository
from app.schemas.book import (
    BookCreateRequest,
    BookListResponse,
    BookResponse,
    BookUpdateRequest,
    BorrowResponse,
)
from app.services.prompts import BOOK_SUMMARY_PROMPT, BOOK_SUMMARY_SYSTEM

logger = logging.getLogger(__name__)


class BookService:
    def __init__(
        self,
        db: AsyncSession,
        storage: StorageProvider,
        llm: LLMProvider,
    ) -> None:
        self._book_repo = BookRepository(db)
        self._borrow_repo = BorrowRepository(db)
        self._pref_repo = PreferenceRepository(db)
        self._storage = storage
        self._llm = llm
        self._db = db

    # ── CRUD ──────────────────────────────────────────────────────────

    async def create_book(
        self, data: BookCreateRequest, file: UploadFile
    ) -> BookResponse:
        content = await file.read()
        file_key = await self._storage.save(file.filename or "book.pdf", content)

        file_type = "pdf" if (file.filename or "").lower().endswith(".pdf") else "txt"

        book = Book(
            title=data.title,
            author=data.author,
            isbn=data.isbn,
            genre=data.genre,
            tags=data.tags or [],
            description=data.description,
            file_key=file_key,
            file_type=file_type,
            total_copies=data.total_copies,
            available_copies=data.total_copies,
        )
        book = await self._book_repo.create(book)

        # Fire-and-forget async summarization (runs in background)
        import asyncio

        asyncio.create_task(self._generate_summary(book.id, content, file_type))

        return BookResponse.model_validate(book)

    async def list_books(
        self, page: int = 1, page_size: int = 20
    ) -> BookListResponse:
        books, total = await self._book_repo.list_books(page, page_size)
        return BookListResponse(
            items=[BookResponse.model_validate(b) for b in books],
            total=total,
            page=page,
            page_size=page_size,
        )

    async def get_book(self, book_id: uuid.UUID) -> BookResponse:
        book = await self._book_repo.get_by_id(book_id)
        if not book:
            raise HTTPException(status_code=404, detail="Book not found.")
        return BookResponse.model_validate(book)

    async def update_book(
        self, book_id: uuid.UUID, data: BookUpdateRequest
    ) -> BookResponse:
        book = await self._book_repo.get_by_id(book_id)
        if not book:
            raise HTTPException(status_code=404, detail="Book not found.")

        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(book, field, value)

        # Sync available_copies when total_copies changes
        if "total_copies" in update_data:
            borrowed = book.total_copies - book.available_copies
            book.available_copies = max(book.total_copies - borrowed, 0)

        book = await self._book_repo.update(book)
        return BookResponse.model_validate(book)

    async def delete_book(self, book_id: uuid.UUID) -> None:
        book = await self._book_repo.get_by_id(book_id)
        if not book:
            raise HTTPException(status_code=404, detail="Book not found.")
        await self._storage.delete(book.file_key)
        await self._book_repo.delete(book)

    # ── Borrow / Return ──────────────────────────────────────────────

    async def borrow_book(
        self, book_id: uuid.UUID, user_id: uuid.UUID
    ) -> BorrowResponse:
        book = await self._book_repo.get_by_id(book_id)
        if not book:
            raise HTTPException(status_code=404, detail="Book not found.")
        if book.available_copies < 1:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="No copies available.",
            )

        existing = await self._borrow_repo.get_active_borrow(user_id, book_id)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="You already have this book borrowed.",
            )

        record = BorrowRecord(user_id=user_id, book_id=book_id)
        record = await self._borrow_repo.create(record)
        book.available_copies -= 1
        await self._book_repo.update(book)

        # Update implicit preferences based on borrow
        if book.genre:
            await self._pref_repo.upsert(
                user_id=user_id,
                source="implicit",
                category="genre",
                value=book.genre,
                weight=0.5,
            )
        if book.tags:
            for tag in book.tags:
                await self._pref_repo.upsert(
                    user_id=user_id,
                    source="implicit",
                    category="tag",
                    value=tag,
                    weight=0.3,
                )

        return BorrowResponse.model_validate(record)

    async def return_book(
        self, book_id: uuid.UUID, user_id: uuid.UUID
    ) -> BorrowResponse:
        record = await self._borrow_repo.get_active_borrow(user_id, book_id)
        if not record:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No active borrow found for this book.",
            )

        record.status = "returned"
        record.returned_at = datetime.now(timezone.utc)
        record = await self._borrow_repo.update(record)

        book = await self._book_repo.get_by_id(book_id)
        if book:
            book.available_copies += 1
            await self._book_repo.update(book)

        return BorrowResponse.model_validate(record)

    # ── Async LLM summarization ──────────────────────────────────────

    async def _generate_summary(
        self, book_id: uuid.UUID, raw_content: bytes, file_type: str
    ) -> None:
        """Background task: extract text and generate an AI summary."""
        try:
            if file_type == "pdf":
                from PyPDF2 import PdfReader
                import io

                reader = PdfReader(io.BytesIO(raw_content))
                text = "\n".join(
                    page.extract_text() or "" for page in reader.pages
                )
            else:
                text = raw_content.decode("utf-8", errors="replace")

            # Truncate to ~8000 chars to stay within typical LLM context
            text = text[:8000]
            if not text.strip():
                return

            prompt = BOOK_SUMMARY_PROMPT.format(content=text)
            summary = await self._llm.generate(prompt, system_prompt=BOOK_SUMMARY_SYSTEM)

            # Only write if we got a real response
            if not summary.strip():
                logger.warning("LLM returned empty summary for book %s (LLM may be offline)", book_id)
                return

            from app.infrastructure.database import async_session_factory

            async with async_session_factory() as session:
                book = await session.get(Book, book_id)
                if book:
                    book.ai_summary = summary
                    await session.commit()

            logger.info("Generated summary for book %s", book_id)
        except Exception:
            logger.exception("Failed to generate summary for book %s", book_id)
