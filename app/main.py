"""LuminaLib — FastAPI application entry-point."""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.auth import router as auth_router
from app.api.books import router as books_router
from app.api.recommendations import router as recommendations_router
from app.api.reviews import router as reviews_router
from app.api.seed import router as seed_router
from app.config import settings
from app.infrastructure.database import create_tables

logging.basicConfig(
    level=settings.log_level.upper(),
    format="%(asctime)s %(levelname)-8s %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)

STATIC_DIR = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):  # type: ignore[no-untyped-def]
    """Startup: create tables (dev convenience); shutdown: nothing special."""
    logger.info("Creating database tables …")
    await create_tables()
    logger.info("LuminaLib ready — open http://localhost:8000 in your browser.")
    yield
    logger.info("Shutting down …")


app = FastAPI(
    title="LuminaLib",
    description="Intelligent Library System with GenAI-powered insights",
    version="1.0.0",
    lifespan=lifespan,
)

# ── CORS (allow frontend on any origin during dev) ────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Register API routers ─────────────────────────────────────────────
app.include_router(auth_router)
app.include_router(books_router)
app.include_router(reviews_router)
app.include_router(recommendations_router)
app.include_router(seed_router)


@app.get("/health", tags=["System"])
async def health() -> dict:
    return {"status": "healthy", "service": "luminalib"}


# ── Serve the frontend UI ────────────────────────────────────────────
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/", include_in_schema=False)
    async def serve_ui():  # type: ignore[no-untyped-def]
        return FileResponse(str(STATIC_DIR / "index.html"))
