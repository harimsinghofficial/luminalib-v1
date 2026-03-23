"""Pydantic schemas for review endpoints."""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class ReviewCreateRequest(BaseModel):
    rating: int = Field(ge=1, le=5)
    content: str = Field(min_length=10)


class ReviewResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    book_id: uuid.UUID
    rating: int
    content: str
    sentiment_label: str | None
    sentiment_score: float | None
    created_at: datetime

    model_config = {"from_attributes": True}


class BookAnalysisResponse(BaseModel):
    book_id: uuid.UUID
    review_count: int
    average_rating: float | None
    review_consensus: str | None
