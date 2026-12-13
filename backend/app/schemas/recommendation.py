"""Validated request and response models for product recommendations."""

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.product import Product
from app.services.recommender.base import RecommendationSignals


class RecommendationRequest(BaseModel):
    """Input payload for an occasion-based recommendation request."""

    occasion: str = Field(min_length=2, max_length=100)
    limit: int = Field(default=12, ge=1, le=50)

    @field_validator("occasion", mode="before")
    @classmethod
    def strip_occasion(cls, value: object) -> object:
        """Trim surrounding whitespace before applying length validation."""
        return value.strip() if isinstance(value, str) else value


class UnderstoodOccasion(BaseModel):
    """Resolved occasion metadata suitable for recommendation clients."""

    name: str | None
    matched_by: Literal[
        "exact", "alias", "fuzzy", "contains", "semantic", "none"
    ]
    confidence: float = Field(ge=0.0, le=1.0)
    matched_text: str
    alternatives: list[str]
    known: bool


class RecommendationExplanation(BaseModel):
    """Normalized signal summary and user-facing recommendation strength."""

    lexical: float = Field(ge=0.0, le=1.0)
    dense: float = Field(ge=0.0, le=1.0)
    category_fit: float = Field(ge=0.0, le=1.0)
    title_match: float = Field(ge=0.0, le=1.0)
    strength: Literal["strong", "good", "weak"]


class RecommendationResult(BaseModel):
    """A recommendation result with additive explanation metadata."""

    product: Product
    score: float = Field(ge=0.0, le=1.0)
    reasons: list[str]
    explanation: RecommendationExplanation
    signals: RecommendationSignals | None = None


class RecommendationResponse(BaseModel):
    """Occasion and scored products returned by the recommendation API."""

    occasion: str
    total: int
    understood: UnderstoodOccasion
    results: list[RecommendationResult]
