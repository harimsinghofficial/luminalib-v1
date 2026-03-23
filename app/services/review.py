"""Review service — submit reviews, trigger async sentiment analysis."""

import asyncio
import json
import logging
import uuid

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.interfaces.llm import LLMProvider
from app.models.review import Review
from app.repositories.borrow import BorrowRepository
from app.repositories.review import ReviewRepository
from app.schemas.review import BookAnalysisResponse, ReviewCreateRequest, ReviewResponse
from app.services.prompts import (
    REVIEW_CONSENSUS_PROMPT,
    REVIEW_CONSENSUS_SYSTEM,
    REVIEW_SENTIMENT_PROMPT,
    REVIEW_SENTIMENT_SYSTEM,
)

logger = logging.getLogger(__name__)


class ReviewService:
    def __init__(self, db: AsyncSession, llm: LLMProvider) -> None:
        self._review_repo = ReviewRepository(db)
        self._borrow_repo = BorrowRepository(db)
        self._llm = llm
        self._db = db

    async def submit_review(
        self,
        book_id: uuid.UUID,
        user_id: uuid.UUID,
        data: ReviewCreateRequest,
    ) -> ReviewResponse:
        # Constraint: must have borrowed the book
        if not await self._borrow_repo.has_ever_borrowed(user_id, book_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You must borrow this book before reviewing it.",
            )

        review = Review(
            user_id=user_id,
            book_id=book_id,
            rating=data.rating,
            content=data.content,
        )
        review = await self._review_repo.create(review)

        # Fire-and-forget async tasks
        asyncio.create_task(self._analyze_sentiment(review.id, data.content))
        asyncio.create_task(self._update_consensus(book_id))

        return ReviewResponse.model_validate(review)

    async def get_analysis(self, book_id: uuid.UUID) -> BookAnalysisResponse:
        count = await self._review_repo.get_review_count(book_id)
        avg_rating = await self._review_repo.get_average_rating(book_id)

        from app.repositories.book import BookRepository

        book_repo = BookRepository(self._db)
        book = await book_repo.get_by_id(book_id)
        consensus = book.review_consensus if book else None

        return BookAnalysisResponse(
            book_id=book_id,
            review_count=count,
            average_rating=round(avg_rating, 2) if avg_rating else None,
            review_consensus=consensus,
        )

    # ── Async background tasks ────────────────────────────────────────

    async def _analyze_sentiment(
        self, review_id: uuid.UUID, review_text: str
    ) -> None:
        """Background task: use LLM to extract sentiment from a single review."""
        try:
            prompt = REVIEW_SENTIMENT_PROMPT.format(review_text=review_text)
            raw = await self._llm.generate(prompt, system_prompt=REVIEW_SENTIMENT_SYSTEM)

            if not raw.strip():
                logger.warning("LLM offline — skipping sentiment for review %s", review_id)
                return

            # Parse the JSON response from LLM
            try:
                result = json.loads(raw.strip())
                label = result.get("label", "neutral")
                score = float(result.get("score", 0.5))
            except (json.JSONDecodeError, ValueError):
                label = "neutral"
                score = 0.5

            from app.infrastructure.database import async_session_factory

            async with async_session_factory() as session:
                review = await session.get(Review, review_id)
                if review:
                    review.sentiment_label = label
                    review.sentiment_score = score
                    await session.commit()

            logger.info("Sentiment for review %s: %s (%.2f)", review_id, label, score)
        except Exception:
            logger.exception("Sentiment analysis failed for review %s", review_id)

    async def _update_consensus(self, book_id: uuid.UUID) -> None:
        """Background task: regenerate the rolling review consensus for a book."""
        try:
            from app.infrastructure.database import async_session_factory
            from app.models.book import Book

            async with async_session_factory() as session:
                review_repo = ReviewRepository(session)
                reviews = await review_repo.get_by_book(book_id)

                if not reviews:
                    return

                reviews_text = "\n\n".join(
                    f"Rating: {r.rating}/5\n{r.content}" for r in reviews
                )
                prompt = REVIEW_CONSENSUS_PROMPT.format(reviews=reviews_text)
                consensus = await self._llm.generate(
                    prompt, system_prompt=REVIEW_CONSENSUS_SYSTEM
                )

                if not consensus.strip():
                    logger.warning("LLM offline — keeping existing consensus for book %s", book_id)
                    return

                book = await session.get(Book, book_id)
                if book:
                    book.review_consensus = consensus
                    await session.commit()

            logger.info("Updated review consensus for book %s", book_id)
        except Exception:
            logger.exception("Consensus update failed for book %s", book_id)
