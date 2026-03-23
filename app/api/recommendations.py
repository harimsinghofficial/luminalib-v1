"""Recommendation endpoints: personalised ML-based book suggestions."""

import uuid

from fastapi import APIRouter, Depends, Query

from app.dependencies import get_current_user_id, get_recommendation_service
from app.schemas.recommendation import RecommendationResponse
from app.services.recommendation import RecommendationService

router = APIRouter(tags=["Intel"])


@router.get("/recommendations", response_model=RecommendationResponse)
async def get_recommendations(
    limit: int = Query(10, ge=1, le=50),
    user_id: uuid.UUID = Depends(get_current_user_id),
    svc: RecommendationService = Depends(get_recommendation_service),
) -> RecommendationResponse:
    """Get ML-based book suggestions for the current user."""
    return await svc.get_recommendations(user_id, limit)
