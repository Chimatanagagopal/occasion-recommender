"""Recommendation API schemas."""

from pydantic import BaseModel, Field


class RecommendationRequest(BaseModel):
    """Input payload for an occasion-based recommendation request."""

    occasion: str = Field(min_length=1)
