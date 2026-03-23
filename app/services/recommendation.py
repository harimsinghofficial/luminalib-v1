"""Recommendation engine — hybrid content-based + collaborative filtering.

Strategy (see ARCHITECTURE.md):
1. Content-Based: match user preferences (genres, tags, authors from borrow
   history) against book attributes using cosine similarity on TF-IDF vectors.
2. Collaborative Filtering: users who borrowed similar books get correlated;
   books borrowed by similar users are recommended.
3. Hybrid scoring: weighted blend of both signals.
"""

import logging
import uuid
from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.book import Book
from app.models.borrow import BorrowRecord
from app.models.preference import UserPreference
from app.repositories.book import BookRepository
from app.repositories.preference import PreferenceRepository
from app.schemas.recommendation import RecommendationItem, RecommendationResponse

logger = logging.getLogger(__name__)

# Weights for hybrid scoring
CONTENT_WEIGHT = 0.6
COLLAB_WEIGHT = 0.4


class RecommendationService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._book_repo = BookRepository(db)
        self._pref_repo = PreferenceRepository(db)

    async def get_recommendations(
        self, user_id: uuid.UUID, limit: int = 10
    ) -> RecommendationResponse:
        """Return personalised book recommendations for *user_id*."""
        preferences = await self._pref_repo.get_user_preferences(user_id)
        all_books = await self._book_repo.get_all()

        # Get books the user has already borrowed (to exclude)
        borrowed_ids = await self._get_user_borrowed_book_ids(user_id)

        # Candidate books = everything not already borrowed
        candidates = [b for b in all_books if b.id not in borrowed_ids]
        if not candidates:
            return RecommendationResponse(user_id=user_id, recommendations=[])

        # ── Content-based scores ──────────────────────────────────────
        content_scores = self._content_based_scores(preferences, candidates)

        # ── Collaborative filtering scores ────────────────────────────
        collab_scores = await self._collaborative_scores(user_id, candidates)

        # ── Hybrid merge ──────────────────────────────────────────────
        scored: list[tuple[Book, float, str]] = []
        for book in candidates:
            cb = content_scores.get(book.id, 0.0)
            cf = collab_scores.get(book.id, 0.0)
            final = CONTENT_WEIGHT * cb + COLLAB_WEIGHT * cf
            reason = self._build_reason(book, preferences, cb, cf)
            scored.append((book, final, reason))

        scored.sort(key=lambda x: x[1], reverse=True)
        top = scored[:limit]

        items = [
            RecommendationItem(
                book_id=book.id,
                title=book.title,
                author=book.author,
                genre=book.genre,
                score=round(score, 4),
                reason=reason,
            )
            for book, score, reason in top
            if score > 0
        ]

        return RecommendationResponse(user_id=user_id, recommendations=items)

    # ── Internals ─────────────────────────────────────────────────────

    async def _get_user_borrowed_book_ids(
        self, user_id: uuid.UUID
    ) -> set[uuid.UUID]:
        stmt = select(BorrowRecord.book_id).where(
            BorrowRecord.user_id == user_id
        )
        result = await self._db.execute(stmt)
        return {row[0] for row in result.all()}

    @staticmethod
    def _content_based_scores(
        preferences: list[UserPreference], candidates: list[Book]
    ) -> dict[uuid.UUID, float]:
        """Score each candidate by how well it matches user preferences."""
        if not preferences:
            return {}

        pref_map: dict[tuple[str, str], float] = {
            (p.category, p.value.lower()): p.weight for p in preferences
        }

        scores: dict[uuid.UUID, float] = {}
        max_score = 0.0

        for book in candidates:
            score = 0.0

            # Genre match
            if book.genre:
                key = ("genre", book.genre.lower())
                if key in pref_map:
                    score += pref_map[key]

            # Tag matches
            for tag in (book.tags or []):
                key = ("tag", tag.lower())
                if key in pref_map:
                    score += pref_map[key]

            # Author match
            if book.author:
                key = ("author", book.author.lower())
                if key in pref_map:
                    score += pref_map[key]

            scores[book.id] = score
            max_score = max(max_score, score)

        # Normalize to 0-1
        if max_score > 0:
            scores = {k: v / max_score for k, v in scores.items()}

        return scores

    async def _collaborative_scores(
        self, user_id: uuid.UUID, candidates: list[Book]
    ) -> dict[uuid.UUID, float]:
        """Simple item-based collaborative filtering.

        1. Find all books the target user borrowed.
        2. Find other users who also borrowed those books.
        3. Books those similar users borrowed (but the target hasn't) get score.
        """
        my_books = await self._get_user_borrowed_book_ids(user_id)
        if not my_books:
            return {}

        # Find users who borrowed the same books
        stmt = select(
            BorrowRecord.user_id, BorrowRecord.book_id
        ).where(
            BorrowRecord.book_id.in_(my_books),
            BorrowRecord.user_id != user_id,
        )
        result = await self._db.execute(stmt)
        similar_user_ids: set[uuid.UUID] = set()
        overlap_count: dict[uuid.UUID, int] = defaultdict(int)
        for row in result.all():
            similar_user_ids.add(row[0])
            overlap_count[row[0]] += 1

        if not similar_user_ids:
            return {}

        # Get books those similar users borrowed
        stmt2 = select(
            BorrowRecord.book_id, BorrowRecord.user_id
        ).where(
            BorrowRecord.user_id.in_(similar_user_ids),
            BorrowRecord.book_id.notin_(my_books),
        )
        result2 = await self._db.execute(stmt2)

        candidate_ids = {b.id for b in candidates}
        scores: dict[uuid.UUID, float] = defaultdict(float)

        for row in result2.all():
            book_id, sim_user = row[0], row[1]
            if book_id in candidate_ids:
                # Weight by how many books the similar user shares with target
                scores[book_id] += overlap_count.get(sim_user, 1)

        # Normalize
        max_s = max(scores.values()) if scores else 0.0
        if max_s > 0:
            scores = {k: v / max_s for k, v in scores.items()}

        return dict(scores)

    @staticmethod
    def _build_reason(
        book: Book,
        preferences: list[UserPreference],
        cb_score: float,
        cf_score: float,
    ) -> str:
        parts: list[str] = []
        pref_values = {p.value.lower() for p in preferences}

        if book.genre and book.genre.lower() in pref_values:
            parts.append(f"Matches your interest in {book.genre}")
        if cf_score > 0:
            parts.append("Popular among readers with similar taste")
        if not parts:
            parts.append("Recommended based on your reading profile")

        return ". ".join(parts) + "."
