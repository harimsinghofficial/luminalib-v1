"""FastAPI dependency injection wiring.

All injectable factories are defined here so that routers stay clean and
swapping infrastructure backends only requires changing config, not code.
"""

import uuid

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.interfaces.llm import LLMProvider
from app.core.interfaces.storage import StorageProvider
from app.core.security import decode_access_token
from app.infrastructure.database import get_db
from app.infrastructure.llm import get_llm_provider
from app.infrastructure.storage import get_storage_provider
from app.services.auth import AuthService
from app.services.book import BookService
from app.services.recommendation import RecommendationService
from app.services.review import ReviewService

bearer_scheme = HTTPBearer()

# ── Singletons (created once at import time, config-driven) ──────────

_storage: StorageProvider | None = None
_llm: LLMProvider | None = None


def get_storage() -> StorageProvider:
    global _storage
    if _storage is None:
        _storage = get_storage_provider()
    return _storage


def get_llm() -> LLMProvider:
    global _llm
    if _llm is None:
        _llm = get_llm_provider()
    return _llm


# ── Auth dependency ───────────────────────────────────────────────────


async def get_current_user_id(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> uuid.UUID:
    """Extract and validate the user ID from the JWT bearer token."""
    try:
        payload = decode_access_token(credentials.credentials)
        user_id = payload.get("sub")
        if user_id is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token: missing subject.",
            )
        return uuid.UUID(user_id)
    except (JWTError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Could not validate credentials: {exc}",
        )


# ── Service factories ────────────────────────────────────────────────


def get_auth_service(db: AsyncSession = Depends(get_db)) -> AuthService:
    return AuthService(db)


def get_book_service(
    db: AsyncSession = Depends(get_db),
    storage: StorageProvider = Depends(get_storage),
    llm: LLMProvider = Depends(get_llm),
) -> BookService:
    return BookService(db, storage, llm)


def get_review_service(
    db: AsyncSession = Depends(get_db),
    llm: LLMProvider = Depends(get_llm),
) -> ReviewService:
    return ReviewService(db, llm)


def get_recommendation_service(
    db: AsyncSession = Depends(get_db),
) -> RecommendationService:
    return RecommendationService(db)
