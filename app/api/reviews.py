"""Review endpoints: submit review, get analysis."""

import uuid

from fastapi import APIRouter, Depends

from app.dependencies import get_current_user_id, get_review_service
from app.schemas.review import BookAnalysisResponse, ReviewCreateRequest, ReviewResponse
from app.services.review import ReviewService

router = APIRouter(tags=["Reviews"])


@router.post(
    "/books/{book_id}/reviews",
    response_model=ReviewResponse,
    status_code=201,
)
async def submit_review(
    book_id: uuid.UUID,
    data: ReviewCreateRequest,
    user_id: uuid.UUID = Depends(get_current_user_id),
    svc: ReviewService = Depends(get_review_service),
) -> ReviewResponse:
    """Submit a review. Triggers async sentiment analysis and consensus update."""
    return await svc.submit_review(book_id, user_id, data)


@router.get(
    "/books/{book_id}/analysis",
    response_model=BookAnalysisResponse,
)
async def get_analysis(
    book_id: uuid.UUID,
    _user_id: uuid.UUID = Depends(get_current_user_id),
    svc: ReviewService = Depends(get_review_service),
) -> BookAnalysisResponse:
    """Get GenAI-aggregated summary of all reviews for a book."""
    return await svc.get_analysis(book_id)
