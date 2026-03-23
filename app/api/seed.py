"""Seed / Demo data endpoint — populates the DB with sample books, users, and reviews."""

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.infrastructure.database import get_db
from app.models.book import Book
from app.models.borrow import BorrowRecord
from app.models.preference import UserPreference
from app.models.review import Review
from app.models.user import User

router = APIRouter(prefix="/seed", tags=["Seed / Demo"])

# ── Sample Books ──────────────────────────────────────────────────────
DEMO_BOOKS = [
    {
        "title": "The Pragmatic Programmer",
        "author": "David Thomas & Andrew Hunt",
        "genre": "Technology",
        "tags": ["programming", "software-engineering", "best-practices"],
        "description": "A classic guide to software craftsmanship that covers everything from personal responsibility and career development to architectural techniques for keeping code flexible and easy to adapt.",
        "isbn": "978-0135957059",
        "total_copies": 3,
    },
    {
        "title": "Dune",
        "author": "Frank Herbert",
        "genre": "Science Fiction",
        "tags": ["sci-fi", "classic", "space-opera", "politics"],
        "description": "Set on the desert planet Arrakis, Dune is the story of Paul Atreides as he navigates political intrigue, religious prophecy, and ecological transformation in a struggle for control of the universe's most valuable resource.",
        "isbn": "978-0441172719",
        "total_copies": 5,
    },
    {
        "title": "Sapiens: A Brief History of Humankind",
        "author": "Yuval Noah Harari",
        "genre": "History",
        "tags": ["history", "anthropology", "evolution", "non-fiction"],
        "description": "A sweeping narrative of humankind's creation and evolution that explores how biology and history have defined and shaped our understanding of what it means to be human.",
        "isbn": "978-0062316097",
        "total_copies": 4,
    },
    {
        "title": "Clean Code",
        "author": "Robert C. Martin",
        "genre": "Technology",
        "tags": ["programming", "clean-code", "software-engineering"],
        "description": "A handbook of agile software craftsmanship with practical advice on writing readable, maintainable, and elegant code through meaningful names, functions, comments, formatting, and error handling.",
        "isbn": "978-0132350884",
        "total_copies": 2,
    },
    {
        "title": "The Great Gatsby",
        "author": "F. Scott Fitzgerald",
        "genre": "Fiction",
        "tags": ["classic", "american-literature", "drama"],
        "description": "A portrait of the Jazz Age in all its decadence and excess, Gatsby captured the spirit of the author's generation and earned itself a permanent place in American mythology.",
        "isbn": "978-0743273565",
        "total_copies": 6,
    },
    {
        "title": "Thinking, Fast and Slow",
        "author": "Daniel Kahneman",
        "genre": "Psychology",
        "tags": ["psychology", "behavioral-economics", "decision-making"],
        "description": "Nobel laureate Daniel Kahneman takes us on a groundbreaking tour of the mind and explains the two systems that drive the way we think — fast intuitive thinking and slow deliberate thinking.",
        "isbn": "978-0374533557",
        "total_copies": 3,
    },
    {
        "title": "The Hitchhiker's Guide to the Galaxy",
        "author": "Douglas Adams",
        "genre": "Science Fiction",
        "tags": ["sci-fi", "comedy", "classic", "adventure"],
        "description": "Seconds before Earth is demolished to make way for a galactic freeway, Arthur Dent is plucked off the planet by his friend Ford Prefect, beginning an absurd journey through space.",
        "isbn": "978-0345391803",
        "total_copies": 4,
    },
    {
        "title": "Atomic Habits",
        "author": "James Clear",
        "genre": "Self-Help",
        "tags": ["habits", "productivity", "self-improvement"],
        "description": "A practical guide to breaking bad habits and building good ones, based on the science of tiny changes that deliver remarkable results over time.",
        "isbn": "978-0735211292",
        "total_copies": 5,
    },
    {
        "title": "1984",
        "author": "George Orwell",
        "genre": "Fiction",
        "tags": ["dystopia", "classic", "political-fiction"],
        "description": "A dystopian social science fiction novel and cautionary tale about the dangers of totalitarianism. It centres on the consequences of government over-reach, mass surveillance, and repressive regimentation.",
        "isbn": "978-0451524935",
        "total_copies": 4,
    },
    {
        "title": "Designing Data-Intensive Applications",
        "author": "Martin Kleppmann",
        "genre": "Technology",
        "tags": ["distributed-systems", "databases", "software-architecture"],
        "description": "A deep dive into the principles and practicalities of data systems, covering replication, partitioning, transactions, and the architecture of large-scale applications.",
        "isbn": "978-1449373320",
        "total_copies": 2,
    },
    {
        "title": "The Alchemist",
        "author": "Paulo Coelho",
        "genre": "Fiction",
        "tags": ["philosophy", "adventure", "classic", "fable"],
        "description": "A story of Santiago, an Andalusian shepherd boy who yearns to travel in search of a worldly treasure. His quest leads him to riches far different from what he originally sought.",
        "isbn": "978-0062315007",
        "total_copies": 5,
    },
    {
        "title": "Deep Learning",
        "author": "Ian Goodfellow, Yoshua Bengio & Aaron Courville",
        "genre": "Technology",
        "tags": ["AI", "machine-learning", "neural-networks", "deep-learning"],
        "description": "The definitive textbook on deep learning, covering mathematical foundations, modern practical methodologies, and research perspectives on artificial intelligence.",
        "isbn": "978-0262035613",
        "total_copies": 2,
    },
]

# ── Sample Reviews ────────────────────────────────────────────────────
DEMO_REVIEWS = [
    # (book_index, rating, content, sentiment_label, sentiment_score)
    (0, 5, "An absolute must-read for any software developer. The tips about DRY and orthogonality changed how I write code every day.", "positive", 0.95),
    (0, 4, "Great principles but some examples feel dated. The core ideas are timeless though and still highly relevant.", "positive", 0.78),
    (1, 5, "A masterpiece of world-building. Herbert created an entire universe with its own politics, ecology, and religion. Breathtaking.", "positive", 0.97),
    (1, 4, "Dense but rewarding. The political intrigue is fascinating but it took me a while to get into the rhythm of the prose.", "positive", 0.72),
    (1, 3, "Overhyped in my opinion. The world is interesting but the characters felt flat to me. Still worth reading for the ideas.", "mixed", 0.50),
    (2, 5, "Mind-blowing perspective on human history. Harari connects dots I never would have seen. Changed how I think about civilization.", "positive", 0.93),
    (2, 4, "Fascinating overview but sometimes oversimplifies complex topics. Still one of the best popular history books out there.", "positive", 0.75),
    (3, 5, "Every programmer should read this. The chapter on meaningful names alone is worth the price of the book.", "positive", 0.92),
    (3, 3, "Good advice but feels preachy at times. Some rules are too rigid for real-world messy codebases.", "mixed", 0.55),
    (4, 5, "Fitzgerald's prose is pure poetry. The green light, the parties, the tragedy — every detail is perfection.", "positive", 0.96),
    (4, 4, "A beautiful and tragic story. Short but every sentence carries weight. The ending haunts you.", "positive", 0.82),
    (5, 5, "Completely changed how I understand my own thinking. The examples of cognitive biases are eye-opening.", "positive", 0.91),
    (6, 5, "Hilarious and deeply philosophical at the same time. The answer is 42 and that's all you need to know.", "positive", 0.94),
    (6, 5, "I've read this five times and it gets funnier each time. Douglas Adams was a genius of comedic sci-fi.", "positive", 0.96),
    (7, 4, "Practical and actionable. The habit stacking technique worked immediately for me. Simple but powerful ideas.", "positive", 0.83),
    (7, 5, "This book genuinely changed my life. I built a reading habit, exercise routine, and morning ritual all from the techniques here.", "positive", 0.95),
    (8, 5, "Terrifyingly relevant today. Orwell's vision of surveillance and thought control feels prophetic. Essential reading.", "positive", 0.88),
    (8, 4, "Dark and powerful. The world-building is oppressive in the best way. Not a comfortable read but an important one.", "positive", 0.76),
    (9, 5, "The bible of distributed systems. Every chapter is dense with insights. I keep coming back to it as a reference.", "positive", 0.94),
    (10, 4, "A simple but profound story about following your dreams. The writing is beautiful and the message is universal.", "positive", 0.80),
    (11, 5, "The most comprehensive deep learning resource available. The math is rigorous but explained clearly. A masterpiece of technical writing.", "positive", 0.93),
    (11, 3, "Very heavy on math. Great as a reference but hard to read cover-to-cover unless you have a strong linear algebra background.", "mixed", 0.52),
]


@router.post("/demo", status_code=201)
async def load_demo_data(db: AsyncSession = Depends(get_db)) -> dict:
    """Populate the database with demo books, users, borrows, and reviews.

    This creates:
    - 3 demo users (alice, bob, charlie)
    - 12 books across multiple genres
    - Borrow records
    - 22 reviews with pre-filled sentiment data
    - User preferences (implicit from borrows)

    Safe to call multiple times — it checks if demo data already exists.
    """
    from sqlalchemy import select, func

    # Check if demo data already exists
    count = (await db.execute(select(func.count()).select_from(Book))).scalar() or 0
    if count > 0:
        return {"message": "Demo data already loaded!", "books": count}

    now = datetime.now(timezone.utc)

    # ── Create demo users ─────────────────────────────────────────────
    users = [
        User(
            id=uuid.uuid4(),
            email="alice@luminalib.demo",
            username="alice",
            hashed_password=hash_password("password123"),
            full_name="Alice Johnson",
        ),
        User(
            id=uuid.uuid4(),
            email="bob@luminalib.demo",
            username="bob",
            hashed_password=hash_password("password123"),
            full_name="Bob Smith",
        ),
        User(
            id=uuid.uuid4(),
            email="charlie@luminalib.demo",
            username="charlie",
            hashed_password=hash_password("password123"),
            full_name="Charlie Brown",
        ),
    ]
    for u in users:
        db.add(u)
    await db.flush()

    # ── Create books ──────────────────────────────────────────────────
    books: list[Book] = []
    for bd in DEMO_BOOKS:
        book = Book(
            id=uuid.uuid4(),
            title=bd["title"],
            author=bd["author"],
            genre=bd["genre"],
            tags=bd["tags"],
            description=bd["description"],
            isbn=bd.get("isbn"),
            file_key=f"demo_{uuid.uuid4().hex[:8]}.pdf",
            file_type="pdf",
            total_copies=bd["total_copies"],
            available_copies=bd["total_copies"],
            ai_summary=f"AI Summary: \"{bd['title']}\" by {bd['author']} is a widely acclaimed work in the {bd['genre']} genre. {bd['description']} This book has received praise for its depth, clarity, and lasting impact on readers across multiple generations. It continues to be a highly recommended read for anyone interested in {bd['genre'].lower()} literature.",
        )
        books.append(book)
        db.add(book)
    await db.flush()

    # ── Create borrow records ─────────────────────────────────────────
    # Alice borrows tech + sci-fi books
    alice_borrows = [0, 1, 3, 6, 9, 11]
    # Bob borrows fiction + history
    bob_borrows = [1, 2, 4, 7, 8, 10]
    # Charlie borrows a mix
    charlie_borrows = [0, 2, 5, 6, 7, 8]

    borrow_map = [
        (users[0], alice_borrows),
        (users[1], bob_borrows),
        (users[2], charlie_borrows),
    ]

    for user, book_indices in borrow_map:
        for bi in book_indices:
            book = books[bi]
            record = BorrowRecord(
                user_id=user.id,
                book_id=book.id,
                status="borrowed",
                borrowed_at=now,
            )
            db.add(record)
            book.available_copies = max(book.available_copies - 1, 0)

            # Add implicit preferences
            if book.genre:
                pref = UserPreference(
                    user_id=user.id,
                    source="implicit",
                    category="genre",
                    value=book.genre,
                    weight=0.5,
                )
                db.add(pref)
            for tag in (book.tags or [])[:2]:
                pref = UserPreference(
                    user_id=user.id,
                    source="implicit",
                    category="tag",
                    value=tag,
                    weight=0.3,
                )
                db.add(pref)
    await db.flush()

    # ── Create reviews ────────────────────────────────────────────────
    # Assign reviews to users who borrowed those books
    review_user_map = {
        0: users[0],  # Pragmatic Programmer → Alice
        1: users[0],  # Dune → Alice (first), Bob (second+)
        2: users[1],  # Sapiens → Bob
        3: users[0],  # Clean Code → Alice
        4: users[1],  # Gatsby → Bob
        5: users[2],  # Thinking Fast → Charlie
        6: users[0],  # Hitchhiker → Alice
        7: users[1],  # Atomic Habits → Bob
        8: users[1],  # 1984 → Bob
        9: users[0],  # DDIA → Alice
        10: users[1], # Alchemist → Bob
        11: users[0], # Deep Learning → Alice
    }

    for book_idx, rating, content, sentiment_label, sentiment_score in DEMO_REVIEWS:
        # Alternate users for multiple reviews on same book
        user = review_user_map.get(book_idx, users[2])
        review = Review(
            user_id=user.id,
            book_id=books[book_idx].id,
            rating=rating,
            content=content,
            sentiment_label=sentiment_label,
            sentiment_score=sentiment_score,
        )
        db.add(review)
    await db.flush()

    # ── Generate review consensus for books with reviews ──────────────
    reviewed_indices = set(r[0] for r in DEMO_REVIEWS)
    for bi in reviewed_indices:
        book = books[bi]
        book_reviews = [r for r in DEMO_REVIEWS if r[0] == bi]
        avg = sum(r[1] for r in book_reviews) / len(book_reviews)
        sentiments = [r[3] for r in book_reviews]
        pos_count = sentiments.count("positive")

        book.review_consensus = (
            f"Based on {len(book_reviews)} reader reviews, \"{book.title}\" has an average "
            f"rating of {avg:.1f}/5. {pos_count} out of {len(book_reviews)} reviewers expressed "
            f"positive sentiment. Readers consistently praise the book's "
            f"{'depth and quality' if avg >= 4.5 else 'content and ideas'}, "
            f"though {'some note it can be demanding for newcomers' if any(s == 'mixed' for s in sentiments) else 'the reception is overwhelmingly positive'}. "
            f"Overall, this is considered {'an essential' if avg >= 4.5 else 'a recommended'} read "
            f"in the {book.genre} genre."
        )

    return {
        "message": "Demo data loaded successfully!",
        "users": [
            {"username": "alice", "email": "alice@luminalib.demo", "password": "password123"},
            {"username": "bob", "email": "bob@luminalib.demo", "password": "password123"},
            {"username": "charlie", "email": "charlie@luminalib.demo", "password": "password123"},
        ],
        "books": len(books),
        "reviews": len(DEMO_REVIEWS),
        "tip": "Login with any demo user above to explore the full system!",
    }


@router.delete("/demo", status_code=200)
async def clear_demo_data(db: AsyncSession = Depends(get_db)) -> dict:
    """Remove all data from the database (useful for resetting)."""
    from sqlalchemy import text

    tables = ["reviews", "borrow_records", "user_preferences", "books", "users"]
    for table in tables:
        await db.execute(text(f"DELETE FROM {table}"))

    return {"message": "All data cleared."}
