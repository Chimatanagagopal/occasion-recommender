"""Occasion recommendation route definitions."""

from fastapi import APIRouter, Depends, HTTPException, Request

from app.schemas.recommendation import RecommendationRequest, RecommendationResponse
from app.services.recommender.base import Recommender
from app.services.recommender.dependencies import get_recommender

router = APIRouter(prefix="/api", tags=["recommendations"])


@router.post("/recommend", response_model=RecommendationResponse)
async def recommend(
    request: RecommendationRequest,
    http_request: Request,
    recommender: Recommender = Depends(get_recommender),
) -> RecommendationResponse:
    """Return ranked products for a validated occasion."""
    limiter = http_request.app.state.recommendation_rate_limiter
    client_id = http_request.client.host if http_request.client else "unknown"
    if not limiter.allow_request(client_id):
        raise HTTPException(
            status_code=429,
            detail="Recommendation rate limit exceeded. Try again later.",
        )

    results = recommender.recommend(request.occasion, request.limit)
    return RecommendationResponse(
        occasion=request.occasion,
        total=len(results),
        results=results,
    )
