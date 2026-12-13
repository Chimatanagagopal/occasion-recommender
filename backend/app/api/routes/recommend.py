"""Occasion recommendation route definitions."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request

from app.schemas.recommendation import RecommendationRequest, RecommendationResponse
from app.services.recommender.base import DebuggableRecommender, Recommender
from app.services.recommender.dependencies import get_recommender

router = APIRouter(prefix="/api", tags=["recommendations"])


@router.post("/recommend", response_model=None)
async def recommend(
    request: RecommendationRequest,
    http_request: Request,
    debug: bool = False,
    recommender: Recommender = Depends(get_recommender),
) -> RecommendationResponse | dict[str, Any]:
    """Return ranked products for a validated occasion."""
    limiter = http_request.app.state.recommendation_rate_limiter
    client_id = http_request.client.host if http_request.client else "unknown"
    if not limiter.allow_request(client_id):
        raise HTTPException(
            status_code=429,
            detail="Recommendation rate limit exceeded. Try again later.",
        )

    if debug and isinstance(recommender, DebuggableRecommender):
        detailed_results = recommender.recommend_with_signals(
            request.occasion,
            request.limit,
        )
        return {
            "occasion": request.occasion,
            "total": len(detailed_results),
            "results": [
                {
                    **result.model_dump(),
                    "signals": signals.model_dump(),
                }
                for result, signals in detailed_results
            ],
        }

    results = recommender.recommend(request.occasion, request.limit)
    return RecommendationResponse(
        occasion=request.occasion,
        total=len(results),
        results=results,
    )
