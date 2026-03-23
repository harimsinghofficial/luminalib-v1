# LuminaLib — Architecture Document

## 1. High-Level Architecture

LuminaLib follows **Clean Architecture** with four distinct layers:

```
┌──────────────────────────────────────────────────────────┐
│                    API Layer (FastAPI)                    │
│  auth.py · books.py · reviews.py · recommendations.py   │
├──────────────────────────────────────────────────────────┤
│                    Service Layer                          │
│  AuthService · BookService · ReviewService               │
│  RecommendationService · Prompts                         │
├──────────────────────────────────────────────────────────┤
│                   Repository Layer                        │
│  UserRepo · BookRepo · BorrowRepo · ReviewRepo · PrefRepo│
├──────────────────────────────────────────────────────────┤
│                 Infrastructure Layer                      │
│  Database (PostgreSQL) · Storage (Local/S3)              │
│  LLM (Ollama/OpenAI) · Security (JWT/bcrypt)            │
└──────────────────────────────────────────────────────────┘
```

**Dependency Injection** is handled via `app/dependencies.py`. All infrastructure
backends are created through factory functions that read from `app/config.py`,
which loads from `.env` files. This means:

- Swapping **Local Disk → AWS S3**: change `STORAGE_BACKEND=s3` in `.env`.
- Swapping **Ollama → OpenAI**: change `LLM_BACKEND=openai` in `.env`.
- No business logic code changes required.

---

## 2. User Preferences DB Schema Design

The `user_preferences` table uses a **hybrid explicit + implicit** model:

```sql
user_preferences (
    id          UUID PRIMARY KEY,
    user_id     UUID → users.id,
    source      VARCHAR(16),    -- "explicit" | "implicit"
    category    VARCHAR(64),    -- "genre", "author", "tag"
    value       VARCHAR(256),   -- e.g. "science-fiction", "Isaac Asimov"
    weight      FLOAT,          -- 0.0–5.0 affinity score
    metadata    TEXT,           -- optional JSON notes
    updated_at  TIMESTAMPTZ
)
```

### Why this design?

1. **Explicit preferences** let users declare what they like (e.g., "I prefer
   sci-fi"). These are inserted with `source='explicit'` and `weight=1.0`.

2. **Implicit preferences** are derived automatically from user behavior:
   - When a user **borrows** a book, the system upserts preferences for that
     book's genre and tags with `source='implicit'`.
   - Weights accumulate over time (capped at 5.0), so frequently borrowed genres
     naturally rise to the top.

3. **Flexibility**: The `category + value` pattern is an EAV (Entity-Attribute-Value)
   approach that avoids rigid schema changes when adding new preference types.
   Adding "language" or "publication_decade" preferences requires zero migrations.

4. **Scoring**: The `weight` field directly feeds the recommendation engine's
   content-based scoring, making the preference → recommendation pipeline efficient.

---

## 3. Async LLM Generation Strategy

LuminaLib uses **`asyncio.create_task()`** for fire-and-forget background
processing. This was chosen over heavier alternatives (Celery, Redis queues)
because:

### How it works

1. **Book Summarization**: When `POST /books` is called, the file is stored and
   the book record created synchronously. Then `asyncio.create_task()` launches
   `_generate_summary()` which:
   - Extracts text from PDF (via PyPDF2) or reads raw text.
   - Sends it to the configured LLM provider.
   - Writes the `ai_summary` field back using a **fresh DB session** (to avoid
     holding the request's session open).

2. **Review Sentiment Analysis**: When `POST /books/{id}/reviews` is called, two
   background tasks are spawned:
   - `_analyze_sentiment()`: asks the LLM to return a JSON `{label, score}` for
     the individual review.
   - `_update_consensus()`: fetches all reviews for the book and asks the LLM to
     synthesize a rolling consensus summary.

### Why `asyncio.create_task()` over Celery/Redis?

- **Simplicity**: No additional infrastructure (Redis/RabbitMQ) required.
- **Sufficient for scope**: A library system has moderate throughput; the LLM
  call is the bottleneck, not task dispatch.
- **Production upgrade path**: The `LLMProvider` interface and `prompts.py`
  module are already decoupled — swapping to a Celery task requires wrapping the
  same service methods, not rewriting them.

### Prompt Engineering

All prompts are centralized in `app/services/prompts.py` with clear system
and user prompt separation. This makes prompts:
- Testable in isolation.
- Reusable across different LLM backends.
- Easy to iterate on without touching business logic.

---

## 4. ML Recommendation Model Strategy

The recommendation engine (`app/services/recommendation.py`) uses a **hybrid
approach** combining two signals:

### Content-Based Filtering (60% weight)

- Compares user preferences (genre, tag, author) against book attributes.
- Each preference has a `weight` value; matching books accumulate score.
- Scores are normalized to 0–1 range.

### Collaborative Filtering (40% weight)

- Item-based collaborative filtering:
  1. Find all books the target user has borrowed.
  2. Find other users who also borrowed those same books.
  3. Books those "similar users" borrowed (but the target hasn't) get scored,
     weighted by the overlap count between users.
- Scores are normalized to 0–1 range.

### Hybrid Scoring

Final score = `0.6 × content_score + 0.4 × collab_score`

Books are sorted by final score, and the top N are returned with human-readable
`reason` strings explaining why each was recommended.

### Why this approach?

- **Cold-start handling**: Content-based filtering works even for new users who
  have declared explicit preferences. Collaborative filtering kicks in once there
  is enough borrow history across users.
- **No external ML service**: The algorithm runs in-process using pure Python and
  SQLAlchemy queries — no need for a separate model-serving infrastructure.
- **Extensibility**: The architecture supports adding a TF-IDF or embedding-based
  similarity model later by simply adding another scoring function and blending
  it into the hybrid formula.
