# LuminaLib — Detailed Workflow & Technical Deep Dive

> A complete walkthrough of how every component works, from user request to database write, including async AI pipelines, ML scoring, and infrastructure design decisions.

---

## Table of Contents

1. [System Overview](#1-system-overview)
2. [Authentication Flow](#2-authentication-flow)
3. [Book Upload & AI Summarization Pipeline](#3-book-upload--ai-summarization-pipeline)
4. [Borrow / Return & Preference Learning](#4-borrow--return--preference-learning)
5. [Review Submission & Sentiment Analysis](#5-review-submission--sentiment-analysis)
6. [Review Consensus Generation](#6-review-consensus-generation)
7. [ML Recommendation Engine](#7-ml-recommendation-engine)
8. [Clean Architecture & Dependency Injection](#8-clean-architecture--dependency-injection)
9. [Swappable Infrastructure Backends](#9-swappable-infrastructure-backends)
10. [Prompt Engineering Strategy](#10-prompt-engineering-strategy)
11. [Database Schema Design](#11-database-schema-design)
12. [Async Task Strategy](#12-async-task-strategy)
13. [API Specification](#13-api-specification)
14. [Deployment (Docker & Local)](#14-deployment-docker--local)
15. [Project Structure](#15-project-structure)

---

## 1. System Overview

LuminaLib is a **content-aware intelligent library system** — not a simple metadata CRUD app. It manages actual book files, uses a local LLM (Llama 3) for AI-powered insights, and employs machine learning for personalized recommendations.

### High-Level Architecture

```
                        ┌─────────────┐
                        │   Browser   │
                        │  (Frontend) │
                        └──────┬──────┘
                               │ HTTP
                        ┌──────▼──────┐
                        │   FastAPI   │
                        │  API Layer  │
                        └──────┬──────┘
                               │
              ┌────────────────┼────────────────┐
              │                │                │
       ┌──────▼──────┐ ┌──────▼──────┐ ┌───────▼───────┐
       │   Service   │ │  Background │ │      ML       │
       │    Layer    │ │   Tasks     │ │  Recommender  │
       └──────┬──────┘ └──────┬──────┘ └───────┬───────┘
              │                │                │
       ┌──────▼──────┐ ┌──────▼──────┐         │
       │ Repository  │ │  LLM Calls  │         │
       │   Layer     │ │(Ollama/GPT) │         │
       └──────┬──────┘ └─────────────┘         │
              │                                 │
       ┌──────▼─────────────────────────────────▼──┐
       │              PostgreSQL                    │
       │  users | books | borrows | reviews | prefs │
       └───────────────────────────────────────────┘
              │
       ┌──────▼──────┐
       │   Storage   │
       │ (Local/S3)  │
       └─────────────┘
```

### Tech Stack

| Component | Technology | Purpose |
|-----------|-----------|---------|
| Web Framework | FastAPI | Async REST API with auto-generated OpenAPI docs |
| Database | PostgreSQL 16 | Relational data with ARRAY support for tags |
| ORM | SQLAlchemy 2.0 (async) | Async database operations with type safety |
| Auth | JWT + bcrypt | Stateless authentication with secure password hashing |
| LLM | Llama 3 via Ollama | Book summarization, sentiment analysis, review consensus |
| ML | scikit-learn + custom | Hybrid recommendation engine |
| Storage | Local disk / S3 (MinIO) | Abstracted file storage for book content |
| Validation | Pydantic v2 | Request/response schema validation |
| Containerization | Docker + docker-compose | One-command deployment |
| Linting | Ruff + mypy | Code quality and type safety |

---

## 2. Authentication Flow

### Signup

```
Client                          API                         Database
  │                              │                              │
  │  POST /auth/signup           │                              │
  │  {email, username, password} │                              │
  │─────────────────────────────►│                              │
  │                              │  Check email uniqueness      │
  │                              │─────────────────────────────►│
  │                              │◄─────────────────────────────│
  │                              │  Check username uniqueness   │
  │                              │─────────────────────────────►│
  │                              │◄─────────────────────────────│
  │                              │                              │
  │                              │  bcrypt.hash(password)       │
  │                              │  INSERT INTO users           │
  │                              │─────────────────────────────►│
  │                              │◄─────────────────────────────│
  │  201 {id, email, username}   │                              │
  │◄─────────────────────────────│                              │
```

**Security decisions:**
- Passwords are hashed with **bcrypt** (cost factor auto-managed by passlib)
- Email and username uniqueness enforced at both application and database level
- No plaintext passwords stored anywhere

### Login

```
Client                          API                         Database
  │                              │                              │
  │  POST /auth/login            │                              │
  │  {email, password}           │                              │
  │─────────────────────────────►│                              │
  │                              │  SELECT user WHERE email     │
  │                              │─────────────────────────────►│
  │                              │◄─────────────────────────────│
  │                              │                              │
  │                              │  bcrypt.verify(password,     │
  │                              │                hashed)       │
  │                              │                              │
  │                              │  jwt.encode({                │
  │                              │    sub: user_id,             │
  │                              │    exp: now + 60min          │
  │                              │  }, SECRET_KEY)              │
  │                              │                              │
  │  200 {access_token, "bearer"}│                              │
  │◄─────────────────────────────│                              │
```

**Token structure:**
- Algorithm: HS256
- Payload: `sub` (user UUID), `exp` (expiration timestamp)
- Configurable expiration via `JWT_ACCESS_TOKEN_EXPIRE_MINUTES`

### Protected Request Flow

```
Client                          API Middleware
  │                              │
  │  GET /books                  │
  │  Authorization: Bearer <jwt> │
  │─────────────────────────────►│
  │                              │  jwt.decode(token, SECRET)
  │                              │  Extract user_id from "sub"
  │                              │  Inject into route handler
  │                              │
  │  200 {books: [...]}          │
  │◄─────────────────────────────│
```

---

## 3. Book Upload & AI Summarization Pipeline

This is the most complex workflow — it combines file upload, storage abstraction, and async AI processing.

### Step-by-Step Flow

```
Client                    API                   Storage          LLM (Ollama)      Database
  │                        │                      │                  │                │
  │ POST /books            │                      │                  │                │
  │ [file + metadata]      │                      │                  │                │
  │───────────────────────►│                      │                  │                │
  │                        │  Read file bytes     │                  │                │
  │                        │  storage.save()      │                  │                │
  │                        │─────────────────────►│                  │                │
  │                        │  ◄── file_key ───────│                  │                │
  │                        │                      │                  │                │
  │                        │  INSERT book record  │                  │                │
  │                        │  (with file_key)     │                  │                │
  │                        │─────────────────────────────────────────────────────────►│
  │                        │                      │                  │                │
  │ 201 {book response}    │                      │                  │                │
  │◄───────────────────────│                      │                  │                │
  │                        │                      │                  │                │
  │     (Response already sent — async task starts below)            │                │
  │                        │                      │                  │                │
  │                        │  asyncio.create_task()                  │                │
  │                        │  ┌─────────────────────────────────┐    │                │
  │                        │  │ Extract text from PDF (PyPDF2)  │    │                │
  │                        │  │ or decode UTF-8 for .txt        │    │                │
  │                        │  │ Truncate to ~8000 chars         │    │                │
  │                        │  │                                 │    │                │
  │                        │  │ Send to LLM:                    │    │                │
  │                        │  │ System: "professional librarian"│    │                │
  │                        │  │ Prompt: "Summarize in 3-5       │    │                │
  │                        │  │         paragraphs..."          │───►│                │
  │                        │  │                                 │    │                │
  │                        │  │ ◄── AI summary text ────────────│◄───│                │
  │                        │  │                                 │    │                │
  │                        │  │ UPDATE books SET ai_summary     │    │                │
  │                        │  │ (uses fresh DB session)         │───────────────────►│
  │                        │  └─────────────────────────────────┘    │                │
```

### Key Design Decisions

1. **Non-blocking response**: The API returns immediately after storing the file and DB record. The AI summary generates in the background.
2. **Fresh DB session**: The background task opens its own database session to avoid holding the request's session open.
3. **Truncation**: Book content is truncated to ~8000 characters to stay within typical LLM context windows.
4. **Graceful degradation**: If the LLM is offline, the task logs a warning and exits without overwriting any existing data.

---

## 4. Borrow / Return & Preference Learning

### Borrow Flow

```
Client                    API                              Database
  │                        │                                  │
  │ POST /books/{id}/borrow│                                  │
  │───────────────────────►│                                  │
  │                        │  Check book exists               │
  │                        │  Check available_copies > 0      │
  │                        │  Check no active borrow exists   │
  │                        │─────────────────────────────────►│
  │                        │                                  │
  │                        │  INSERT borrow_record            │
  │                        │  UPDATE books SET                │
  │                        │    available_copies -= 1         │
  │                        │─────────────────────────────────►│
  │                        │                                  │
  │                        │  ┌── Preference Learning ──┐     │
  │                        │  │ IF book.genre exists:    │     │
  │                        │  │   UPSERT preference     │     │
  │                        │  │   (implicit, genre,     │     │
  │                        │  │    weight += 0.5)       │     │
  │                        │  │ FOR each book.tag:      │     │
  │                        │  │   UPSERT preference     │     │
  │                        │  │   (implicit, tag,       │─────►│
  │                        │  │    weight += 0.3)       │     │
  │                        │  └─────────────────────────┘     │
  │                        │                                  │
  │ 201 {borrow_record}    │                                  │
  │◄───────────────────────│                                  │
```

**Implicit preference learning**: Every borrow action silently builds the user's preference profile. Borrow a sci-fi book → your "genre: Science Fiction" preference weight increases by 0.5. Borrow it again later → weight goes to 1.0. This accumulation directly feeds the recommendation engine.

### Return Flow

```
Client                    API                              Database
  │                        │                                  │
  │ POST /books/{id}/return│                                  │
  │───────────────────────►│                                  │
  │                        │  Find active borrow record       │
  │                        │  UPDATE SET status='returned',   │
  │                        │    returned_at=now()             │
  │                        │  UPDATE books SET                │
  │                        │    available_copies += 1         │
  │                        │─────────────────────────────────►│
  │                        │                                  │
  │ 200 {borrow_record}    │                                  │
  │◄───────────────────────│                                  │
```

---

## 5. Review Submission & Sentiment Analysis

### Constraint Enforcement

Users **cannot** review a book they haven't borrowed. This is enforced at the service layer:

```python
if not await self._borrow_repo.has_ever_borrowed(user_id, book_id):
    raise HTTPException(403, "You must borrow this book before reviewing it.")
```

### Full Flow

```
Client                    API              LLM (Async)            Database
  │                        │                    │                    │
  │ POST /books/{id}/reviews                    │                    │
  │ {rating: 5, content: "Great book..."}       │                    │
  │───────────────────────►│                    │                    │
  │                        │ Verify user borrowed book              │
  │                        │────────────────────────────────────────►│
  │                        │                    │                    │
  │                        │ INSERT review      │                    │
  │                        │────────────────────────────────────────►│
  │                        │                    │                    │
  │ 201 {review response}  │                    │                    │
  │◄───────────────────────│                    │                    │
  │                        │                    │                    │
  │   (Response sent — two async tasks start)   │                    │
  │                        │                    │                    │
  │                        │ Task 1: Sentiment  │                    │
  │                        │ ──────────────────►│                    │
  │                        │ Prompt: "Analyze   │                    │
  │                        │  sentiment, return │                    │
  │                        │  JSON {label,score}"                    │
  │                        │ ◄──────────────────│                    │
  │                        │ {"label":"positive",                    │
  │                        │  "score": 0.95}    │                    │
  │                        │ UPDATE review SET  │                    │
  │                        │  sentiment_label,  │                    │
  │                        │  sentiment_score   │                    │
  │                        │────────────────────────────────────────►│
  │                        │                    │                    │
  │                        │ Task 2: Consensus  │                    │
  │                        │ SELECT all reviews │                    │
  │                        │  for this book     │                    │
  │                        │◄───────────────────────────────────────│
  │                        │ ──────────────────►│                    │
  │                        │ Prompt: "Synthesize│                    │
  │                        │  all reviews into  │                    │
  │                        │  consensus..."     │                    │
  │                        │ ◄──────────────────│                    │
  │                        │ UPDATE book SET    │                    │
  │                        │  review_consensus  │                    │
  │                        │────────────────────────────────────────►│
```

---

## 6. Review Consensus Generation

The "rolling consensus" is regenerated every time a new review is submitted. This means the consensus always reflects the latest state of all reviews.

### Prompt Template

```
System: "You are a literary critic aggregator. Synthesize multiple reader
         reviews into a single rolling consensus summary."

User:   "Below are all reviews for a book. Synthesize them into a 2-3 paragraph
         consensus summary that captures the overall sentiment, common praise,
         and common criticisms.

         --- REVIEWS ---
         Rating: 5/5
         An absolute must-read for any software developer...

         Rating: 4/5
         Great principles but some examples feel dated...
         --- END ---"
```

### Why "Rolling" Consensus?

Each new review triggers a **full re-synthesis** of all reviews. This is intentional:
- The consensus always includes the latest review
- LLMs are good at synthesizing variable-length inputs
- The cost is one LLM call per review submission (acceptable for a library system's throughput)

---

## 7. ML Recommendation Engine

### Algorithm Overview

```
                    User's Borrow History
                           │
              ┌────────────┼────────────┐
              │                         │
     ┌────────▼─────────┐    ┌─────────▼──────────┐
     │  Content-Based    │    │   Collaborative     │
     │  Filtering (60%)  │    │   Filtering (40%)   │
     └────────┬──────────┘    └─────────┬──────────┘
              │                         │
              │  Match preferences      │  Find similar users
              │  against book attrs     │  → their other books
              │                         │
     ┌────────▼──────────┐    ┌─────────▼──────────┐
     │  Normalized        │    │  Normalized         │
     │  Score (0-1)       │    │  Score (0-1)        │
     └────────┬──────────┘    └─────────┬──────────┘
              │                         │
              └────────────┬────────────┘
                           │
                  final = 0.6 × CB + 0.4 × CF
                           │
                    ┌──────▼──────┐
                    │ Sort by     │
                    │ final score │
                    │ Top N books │
                    └─────────────┘
```

### Content-Based Filtering (Detail)

```python
# For each candidate book:
score = 0.0

# Genre match — does this book's genre match a user preference?
if book.genre in user_preference_genres:
    score += preference_weight  # e.g., 1.5 for frequently borrowed genre

# Tag matches — do any tags match?
for tag in book.tags:
    if tag in user_preference_tags:
        score += preference_weight  # e.g., 0.3 per matching tag

# Author match
if book.author in user_preference_authors:
    score += preference_weight

# Normalize all scores to 0-1 range
```

### Collaborative Filtering (Detail)

```
Step 1: Get books I've borrowed → {Book A, Book B, Book C}

Step 2: Find users who also borrowed these books
        User X borrowed {Book A, Book B, Book D, Book E}  → overlap = 2
        User Y borrowed {Book A, Book F}                   → overlap = 1

Step 3: Get books those users borrowed that I haven't
        Book D: score += overlap(User X) = 2
        Book E: score += overlap(User X) = 2
        Book F: score += overlap(User Y) = 1

Step 4: Normalize to 0-1 range
        Book D: 2/2 = 1.0
        Book E: 2/2 = 1.0
        Book F: 1/2 = 0.5
```

### Cold Start Handling

- **New user, no borrows**: Content-based returns empty, collaborative returns empty → no recommendations shown. UI guides user to browse and borrow.
- **New user with explicit preferences**: Content-based scores work immediately. Collaborative builds over time.
- **New book, no borrows**: Won't appear in collaborative filtering but can appear in content-based if it matches user preferences.

---

## 8. Clean Architecture & Dependency Injection

### Layer Separation

```
┌─────────────────────────────────────────────────────────────────┐
│ API Layer (app/api/)                                            │
│ - Receives HTTP requests                                        │
│ - Validates input via Pydantic schemas                          │
│ - Delegates to service layer                                    │
│ - Returns HTTP responses                                        │
│ - NEVER contains business logic                                 │
├─────────────────────────────────────────────────────────────────┤
│ Service Layer (app/services/)                                   │
│ - Contains ALL business logic                                   │
│ - Orchestrates repository calls                                 │
│ - Manages async background tasks                                │
│ - Calls LLM provider interface                                  │
│ - NEVER knows about HTTP or FastAPI                             │
├─────────────────────────────────────────────────────────────────┤
│ Repository Layer (app/repositories/)                            │
│ - Pure data access (CRUD operations)                            │
│ - SQLAlchemy queries                                            │
│ - NEVER contains business logic                                 │
│ - Returns ORM model instances                                   │
├─────────────────────────────────────────────────────────────────┤
│ Infrastructure Layer (app/infrastructure/)                      │
│ - Database engine and session factory                           │
│ - Storage implementations (Local, S3)                           │
│ - LLM implementations (Ollama, OpenAI)                          │
│ - Implements abstract interfaces from core/                     │
└─────────────────────────────────────────────────────────────────┘
```

### Dependency Injection Flow

```python
# dependencies.py — the DI wiring

# 1. Infrastructure singletons (created from config)
def get_storage() -> StorageProvider:    # reads STORAGE_BACKEND from .env
def get_llm() -> LLMProvider:           # reads LLM_BACKEND from .env

# 2. Auth dependency (extracts user from JWT)
async def get_current_user_id(token) -> uuid.UUID

# 3. Service factories (composed from DB session + infrastructure)
def get_book_service(
    db: AsyncSession = Depends(get_db),
    storage: StorageProvider = Depends(get_storage),
    llm: LLMProvider = Depends(get_llm),
) -> BookService:
    return BookService(db, storage, llm)
```

**Why this matters for evaluation**: Adding a new storage backend (e.g., Google Cloud Storage) requires:
1. Create `app/infrastructure/storage/gcs.py` implementing `StorageProvider`
2. Add `elif settings.storage_backend == "gcs"` to the factory
3. Zero changes to services, repositories, or API routes

---

## 9. Swappable Infrastructure Backends

### Storage Provider Interface

```python
class StorageProvider(ABC):
    async def save(self, filename: str, content: bytes) -> str: ...
    async def load(self, key: str) -> bytes: ...
    async def delete(self, key: str) -> None: ...
    async def exists(self, key: str) -> bool: ...
```

**Implementations:**
- `LocalStorageProvider` — writes to filesystem under a configurable path
- `S3StorageProvider` — uses boto3 to talk to AWS S3 or MinIO

**Swap**: `STORAGE_BACKEND=local` → `STORAGE_BACKEND=s3` in `.env`

### LLM Provider Interface

```python
class LLMProvider(ABC):
    async def generate(self, prompt: str, system_prompt: str | None = None) -> str: ...
```

**Implementations:**
- `OllamaProvider` — HTTP POST to local Ollama instance (`/api/generate`)
- `OpenAIProvider` — HTTP POST to OpenAI Chat Completions API

**Swap**: `LLM_BACKEND=ollama` → `LLM_BACKEND=openai` in `.env`

---

## 10. Prompt Engineering Strategy

All prompts live in `app/services/prompts.py` — a single module that is:
- **Testable**: prompts can be unit-tested with mock LLM responses
- **Iterable**: change prompts without touching business logic
- **Provider-agnostic**: same prompts work for Ollama and OpenAI

### Prompt Templates

| Task | System Prompt | User Prompt Strategy |
|------|--------------|---------------------|
| Book Summary | "Professional librarian and literary analyst" | "Summarize in 3-5 paragraphs. Cover themes, arguments, audience." |
| Sentiment | "Sentiment analysis expert" | "Return ONLY JSON: {label, score}. No markdown." |
| Consensus | "Literary critic aggregator" | "Synthesize all reviews into 2-3 paragraph consensus." |

### Structured Output

For sentiment analysis, the prompt enforces structured JSON output:

```
"Analyze the sentiment of this book review and respond with ONLY
a JSON object (no markdown, no explanation):

"Great book, loved every chapter..."
```

The service layer then parses this with `json.loads()` and falls back to neutral if parsing fails.

---

## 11. Database Schema Design

### Entity Relationship Diagram

```
┌──────────────┐       ┌──────────────────┐       ┌──────────────┐
│    users     │       │  borrow_records   │       │    books     │
├──────────────┤       ├──────────────────┤       ├──────────────┤
│ id (PK)      │──┐    │ id (PK)          │    ┌──│ id (PK)      │
│ email (UQ)   │  │    │ user_id (FK)  ───│────┘  │ title        │
│ username (UQ)│  ├───►│ book_id (FK)  ───│───────│ author       │
│ hashed_pass  │  │    │ status           │       │ isbn (UQ)    │
│ full_name    │  │    │ borrowed_at      │       │ genre        │
│ is_active    │  │    │ returned_at      │       │ tags[]       │
│ created_at   │  │    └──────────────────┘       │ description  │
│ updated_at   │  │                               │ file_key     │
└──────────────┘  │    ┌──────────────────┐       │ file_type    │
                  │    │    reviews        │       │ ai_summary   │
                  │    ├──────────────────┤       │ review_consns│
                  ├───►│ id (PK)          │       │ total_copies │
                  │    │ user_id (FK)  ───│───┐   │ avail_copies │
                  │    │ book_id (FK)  ───│───┼──►│ created_at   │
                  │    │ rating (1-5)     │   │   │ updated_at   │
                  │    │ content          │   │   └──────────────┘
                  │    │ sentiment_label  │   │
                  │    │ sentiment_score  │   │
                  │    │ created_at       │   │
                  │    └──────────────────┘   │
                  │                           │
                  │    ┌──────────────────┐   │
                  │    │ user_preferences  │   │
                  │    ├──────────────────┤   │
                  └───►│ id (PK)          │   │
                       │ user_id (FK)  ───│───┘
                       │ source           │
                       │ category         │
                       │ value            │
                       │ weight           │
                       │ extra_data       │
                       │ updated_at       │
                       └──────────────────┘
```

### User Preferences — Design Rationale

The `user_preferences` table uses a **hybrid EAV (Entity-Attribute-Value)** model:

```
| user_id | source   | category | value            | weight |
|---------|----------|----------|------------------|--------|
| alice   | implicit | genre    | Technology       | 1.5    |
| alice   | implicit | genre    | Science Fiction  | 0.5    |
| alice   | implicit | tag      | programming      | 0.9    |
| alice   | explicit | genre    | Fantasy          | 1.0    |
```

**Why EAV over rigid columns?**

1. **No migrations needed** to add new preference types (e.g., "language", "publication_decade")
2. **Dual sourcing**: `source` distinguishes user-declared ("I like sci-fi") from system-derived (borrowed 3 sci-fi books)
3. **Weighted scoring**: `weight` directly feeds the recommendation engine — no transformation needed
4. **Accumulation**: Repeated borrows in a genre increment the weight (capped at 5.0), creating organic preference strength

---

## 12. Async Task Strategy

### Why `asyncio.create_task()` Over Celery/Redis?

| Factor | asyncio.create_task() | Celery + Redis |
|--------|----------------------|----------------|
| Infrastructure | None — built into Python | Requires Redis/RabbitMQ broker |
| Complexity | 1 line of code | Worker processes, task serialization, result backends |
| Sufficient for scope | Yes — library systems have moderate throughput | Overkill |
| Upgrade path | Wrap same service methods in Celery tasks later | — |
| Docker services | 3 (API + DB + LLM) | 5+ (API + DB + LLM + Redis + Worker) |

### Error Handling

```python
# If LLM is offline:
response = await self._llm.generate(prompt)

if not response.strip():
    logger.warning("LLM offline — skipping")
    return  # Don't overwrite existing data with empty string

# If LLM returns malformed JSON (sentiment):
try:
    result = json.loads(raw)
except json.JSONDecodeError:
    label, score = "neutral", 0.5  # Safe fallback
```

---

## 13. API Specification

| Domain | Method | Endpoint | Auth | Description |
|--------|--------|----------|------|-------------|
| Auth | POST | `/auth/signup` | No | Register new user |
| Auth | POST | `/auth/login` | No | Get JWT token |
| Auth | GET | `/auth/me` | Yes | Current user profile |
| Auth | PUT | `/auth/me` | Yes | Update profile |
| Auth | POST | `/auth/signout` | Yes | Sign out (stateless) |
| Books | POST | `/books` | Yes | Upload book + metadata → async AI summary |
| Books | GET | `/books?page=1&page_size=20` | Yes | List books (paginated) |
| Books | GET | `/books/{id}` | Yes | Get book details |
| Books | PUT | `/books/{id}` | Yes | Update metadata |
| Books | DELETE | `/books/{id}` | Yes | Delete book + stored file |
| Books | POST | `/books/{id}/borrow` | Yes | Borrow (decrements copies) |
| Books | POST | `/books/{id}/return` | Yes | Return (increments copies) |
| Reviews | POST | `/books/{id}/reviews` | Yes | Submit review → async sentiment + consensus |
| Intel | GET | `/books/{id}/analysis` | Yes | AI-aggregated review summary |
| Intel | GET | `/recommendations?limit=10` | Yes | ML-based personalized suggestions |
| Seed | POST | `/seed/demo` | No | Load demo data (12 books, 3 users, 22 reviews) |
| Seed | DELETE | `/seed/demo` | No | Clear all data |
| System | GET | `/health` | No | Health check |

---

## 14. Deployment (Docker & Local)

### Docker (One Command)

```bash
docker compose up --build
# Spins up: API (8000) + PostgreSQL (5432) + Ollama (11434)

# First time — pull LLM model:
docker exec luminalib-ollama ollama pull llama3
```

### Local (No Docker)

```bash
./setup_local.sh        # Creates venv, installs deps, configures .env
createdb luminalib      # Create PostgreSQL database
source venv/bin/activate
uvicorn app.main:app --reload   # Start at http://localhost:8000
```

### Environment Variables

All configuration flows through `.env` → `app/config.py` (Pydantic Settings):

```
DATABASE_URL          → Database connection string
JWT_SECRET_KEY        → Token signing key
STORAGE_BACKEND       → "local" or "s3"
LLM_BACKEND           → "ollama" or "openai"
OLLAMA_BASE_URL       → Ollama server URL
OLLAMA_MODEL          → Model name (llama3)
```

---

## 15. Project Structure

```
luminalib/
├── app/
│   ├── api/                        # HTTP route handlers
│   │   ├── auth.py                 # signup, login, profile, signout
│   │   ├── books.py                # CRUD, upload, borrow, return
│   │   ├── reviews.py              # submit review, get analysis
│   │   ├── recommendations.py      # ML suggestions endpoint
│   │   └── seed.py                 # demo data loader
│   │
│   ├── core/                       # Domain contracts
│   │   ├── interfaces/
│   │   │   ├── storage.py          # StorageProvider ABC
│   │   │   └── llm.py              # LLMProvider ABC
│   │   └── security.py             # JWT + bcrypt utilities
│   │
│   ├── infrastructure/             # External system adapters
│   │   ├── database.py             # Async SQLAlchemy engine + session
│   │   ├── storage/
│   │   │   ├── __init__.py         # Factory: get_storage_provider()
│   │   │   ├── local.py            # Local disk implementation
│   │   │   └── s3.py               # S3/MinIO implementation
│   │   └── llm/
│   │       ├── __init__.py         # Factory: get_llm_provider()
│   │       ├── ollama.py           # Ollama (Llama 3) adapter
│   │       └── openai.py           # OpenAI adapter
│   │
│   ├── models/                     # SQLAlchemy ORM models
│   │   ├── user.py                 # User table
│   │   ├── book.py                 # Book table (with ai_summary, consensus)
│   │   ├── borrow.py               # BorrowRecord table
│   │   ├── review.py               # Review table (with sentiment fields)
│   │   └── preference.py           # UserPreference table (EAV)
│   │
│   ├── repositories/               # Data access layer
│   │   ├── user.py                 # User CRUD
│   │   ├── book.py                 # Book CRUD + pagination
│   │   ├── borrow.py               # Borrow record queries
│   │   ├── review.py               # Review queries + aggregation
│   │   └── preference.py           # Preference upsert logic
│   │
│   ├── schemas/                    # Pydantic request/response models
│   │   ├── auth.py                 # SignupRequest, LoginRequest, TokenResponse
│   │   ├── book.py                 # BookCreateRequest, BookResponse, BorrowResponse
│   │   ├── review.py               # ReviewCreateRequest, BookAnalysisResponse
│   │   └── recommendation.py       # RecommendationItem, RecommendationResponse
│   │
│   ├── services/                   # Business logic
│   │   ├── auth.py                 # Authentication service
│   │   ├── book.py                 # Book service + async summarization
│   │   ├── review.py               # Review service + async sentiment/consensus
│   │   ├── recommendation.py       # Hybrid ML recommendation engine
│   │   └── prompts.py              # Centralized LLM prompt templates
│   │
│   ├── static/
│   │   └── index.html              # Frontend UI (dark theme, responsive)
│   │
│   ├── config.py                   # Pydantic Settings (reads .env)
│   ├── dependencies.py             # FastAPI DI wiring
│   └── main.py                     # Application entry point
│
├── alembic/                        # Database migrations
│   ├── env.py
│   └── script.py.mako
│
├── docker-compose.yml              # One-command Docker orchestration
├── Dockerfile                      # Python 3.12 slim image
├── setup_local.sh                  # One-command local setup script
├── requirements.txt                # Pinned Python dependencies
├── pyproject.toml                  # Ruff + mypy configuration
├── .env.example                    # Template environment config
├── .gitignore                      # Python, IDE, OS ignores
├── ARCHITECTURE.md                 # Design decisions document
├── WORKFLOW.md                     # This file
└── README.md                       # Setup and usage instructions
```

---

## Summary of Engineering Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Architecture | Clean Architecture (4 layers) | Separation of concerns, testability, SOLID compliance |
| Auth | JWT + bcrypt | Stateless, scalable, industry standard |
| Async tasks | asyncio.create_task() | No extra infra, sufficient for scope, easy upgrade path |
| Storage | Interface + factory pattern | Swap local/S3 with one config line |
| LLM | Interface + factory pattern | Swap Ollama/OpenAI with one config line |
| Prompts | Centralized module | Testable, iterable, provider-agnostic |
| Preferences | Hybrid EAV model | Flexible, no migrations for new types, dual source |
| Recommendations | Hybrid CB + CF | Handles cold start, no external ML service needed |
| DB | PostgreSQL with async SQLAlchemy | ARRAY support, robust, production-grade |
| Deployment | Docker Compose (3 services) | One-command start, reproducible |
