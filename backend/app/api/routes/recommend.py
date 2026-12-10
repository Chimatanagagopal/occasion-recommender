"""Occasion recommendation route definitions."""

from fastapi import APIRouter

from app.schemas.recommendation import RecommendationRequest

router = APIRouter(prefix="/api", tags=["recommendations"])


@router.post("/recommend")
async def recommend(request: RecommendationRequest) -> dict[str, list]:
    """Reserve the recommendation endpoint for later implementation."""
    return {"recommendations": []}
