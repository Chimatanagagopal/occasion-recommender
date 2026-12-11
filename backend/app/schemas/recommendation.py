"""Validated request and response models for product recommendations."""

from pydantic import BaseModel, Field, field_validator

from app.services.recommender.base import ScoredProduct


class RecommendationRequest(BaseModel):
    """Input payload for an occasion-based recommendation request."""

    occasion: str = Field(min_length=2, max_length=100)
    limit: int = Field(default=12, ge=1, le=50)

    @field_validator("occasion", mode="before")
    @classmethod
    def strip_occasion(cls, value: object) -> object:
        """Trim surrounding whitespace before applying length validation."""
        return value.strip() if isinstance(value, str) else value


class RecommendationResponse(BaseModel):
    """Occasion and scored products returned by the recommendation API."""

    occasion: str
    total: int
    results: list[ScoredProduct]
