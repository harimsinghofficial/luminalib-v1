"""Pydantic schemas for recommendation endpoints."""

import uuid

from pydantic import BaseModel


class RecommendationItem(BaseModel):
    book_id: uuid.UUID
    title: str
    author: str
    genre: str | None
    score: float
    reason: str

    model_config = {"from_attributes": True}


class RecommendationResponse(BaseModel):
    user_id: uuid.UUID
    recommendations: list[RecommendationItem]
