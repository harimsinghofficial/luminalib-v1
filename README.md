# LuminaLib — Intelligent Library System

> A production-grade intelligent library system built with **FastAPI**, **PostgreSQL**,
> and **Generative AI** (Llama 3 via Ollama). Features a beautiful web UI, content-aware
> book management, AI-generated summaries, sentiment-analyzed reviews, and ML-powered
> recommendations.

![Python](https://img.shields.io/badge/Python-3.12-blue?logo=python)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-336791?logo=postgresql)
![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?logo=docker)

---

## Features

- **JWT Authentication** — Secure stateless auth with bcrypt password hashing
- **Book Management** — Upload PDF/TXT files, full CRUD, borrow/return tracking
- **AI Book Summaries** — Auto-generated summaries via Llama 3 on book upload
- **Sentiment Analysis** — Every review is analyzed for sentiment by the LLM
- **Review Consensus** — Rolling AI-generated summary of all reader opinions
- **ML Recommendations** — Hybrid content-based + collaborative filtering engine
- **Swappable Backends** — Change storage (Local/S3) or LLM (Ollama/OpenAI) via config
- **Beautiful Web UI** — Dark-themed responsive frontend included
- **Clean Architecture** — DI, interfaces, separated layers, fully typed

---

## Quick Start (Local — No Docker)

### Prerequisites

- Python 3.12+
- PostgreSQL 14+
- (Optional) [Ollama](https://ollama.ai) for AI features

### 1. Clone & Setup

```bash
git clone https://github.com/your-username/luminalib.git
cd luminalib
chmod +x setup_local.sh
./setup_local.sh
```

### 2. Create the Database

```bash
# If using Homebrew PostgreSQL:
createuser -s luminalib 2>/dev/null || true
createdb -O luminalib luminalib 2>/dev/null || true

# Or via psql:
psql -c "CREATE USER luminalib WITH PASSWORD 'luminalib';"
psql -c "CREATE DATABASE luminalib OWNER luminalib;"
```

### 3. Start the Server

```bash
source venv/bin/activate
uvicorn app.main:app --reload
```

### 4. Open the App

Go to **http://localhost:8000** — you'll see the LuminaLib UI.

API docs available at **http://localhost:8000/docs**

### 5. (Optional) Enable AI Features

```bash
# Install Ollama
brew install ollama

# In a separate terminal:
ollama serve

# Pull the model:
ollama pull llama3
```

---

## Quick Start (Docker)

```bash
cp .env.example .env
docker compose up --build

# First time — pull the LLM model:
docker exec luminalib-ollama ollama pull llama3
```

This spins up the API, PostgreSQL, and Ollama in one command.

---

## Screenshots

Open **http://localhost:8000** after starting the server to see:

- **Library view** — Browse all books with availability badges
- **Upload** — Drag & drop book files with metadata
- **Book detail** — AI summary, borrow/return, review analysis
- **Recommendations** — Personalized ML-powered suggestions

---

## API Endpoints

| Domain | Method | Endpoint | Description |
|--------|--------|----------|-------------|
| Auth | POST | `/auth/signup` | Register a new user |
| Auth | POST | `/auth/login` | Get JWT access token |
| Auth | GET | `/auth/me` | Get current user profile |
| Auth | PUT | `/auth/me` | Update profile |
| Auth | POST | `/auth/signout` | Sign out (stateless) |
| Books | POST | `/books` | Upload book + metadata, triggers AI summary |
| Books | GET | `/books` | List books (paginated) |
| Books | GET | `/books/{id}` | Get book details |
| Books | PUT | `/books/{id}` | Update book metadata |
| Books | DELETE | `/books/{id}` | Delete book and file |
| Books | POST | `/books/{id}/borrow` | Borrow a book |
| Books | POST | `/books/{id}/return` | Return a book |
| Reviews | POST | `/books/{id}/reviews` | Submit review (triggers sentiment analysis) |
| Intel | GET | `/books/{id}/analysis` | AI-aggregated review summary |
| Intel | GET | `/recommendations` | ML-based suggestions for current user |

---

## Swapping Providers (Zero Code Changes)

| What | Edit in `.env` |
|------|---------------|
| Storage: Local → S3/MinIO | `STORAGE_BACKEND=s3` + S3 credentials |
| LLM: Ollama → OpenAI | `LLM_BACKEND=openai` + `OPENAI_API_KEY=sk-...` |

Just change the config and restart the server.

---

## Project Structure

```
luminalib/
├── app/
│   ├── api/                    # FastAPI route handlers
│   ├── core/
│   │   ├── interfaces/         # Abstract contracts (Storage, LLM)
│   │   └── security.py         # JWT + password hashing
│   ├── infrastructure/
│   │   ├── database.py         # Async SQLAlchemy engine
│   │   ├── storage/            # Local disk & S3 implementations
│   │   └── llm/                # Ollama & OpenAI implementations
│   ├── models/                 # SQLAlchemy ORM models
│   ├── repositories/           # Data access layer
│   ├── schemas/                # Pydantic request/response models
│   ├── services/               # Business logic + prompts + ML
│   ├── static/                 # Frontend UI (HTML/CSS/JS)
│   ├── config.py               # Pydantic Settings (from .env)
│   ├── dependencies.py         # FastAPI DI wiring
│   └── main.py                 # App entry-point
├── alembic/                    # Database migrations
├── docker-compose.yml          # Docker orchestration
├── Dockerfile
├── setup_local.sh              # One-command local setup
├── ARCHITECTURE.md             # Design decisions document
└── requirements.txt
```

---

## Architecture

See [ARCHITECTURE.md](ARCHITECTURE.md) for detailed design decisions on:

- **User Preferences schema** — hybrid explicit + implicit EAV model
- **Async LLM strategy** — asyncio.create_task() for background AI processing
- **Recommendation engine** — hybrid content-based + collaborative filtering

---

## Development

```bash
source venv/bin/activate

# Lint & format
ruff check app/ --fix
ruff format app/

# Type checking
mypy app/
```

---

## License

MIT
