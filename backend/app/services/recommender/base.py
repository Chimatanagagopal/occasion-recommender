"""Abstract recommendation interface and scored result schema."""

from abc import ABC, abstractmethod
from typing import Protocol, runtime_checkable

from pydantic import BaseModel, Field

from app.schemas.product import Product


class ScoredProduct(BaseModel):
    """A product result with a bounded relevance score and match reasons."""

    product: Product
    score: float = Field(ge=0.0, le=1.0)
    reasons: list[str]


class RecommendationSignals(BaseModel):
    """Hybrid ranking signals exposed only by the optional debug response."""

    lexical: float = Field(ge=0.0, le=1.0)
    dense: float = Field(ge=0.0, le=1.0)
    category_fit: float = Field(ge=0.0, le=1.0)
    title_match: float = Field(ge=0.0, le=1.0)
    penalties: dict[str, float] = Field(default_factory=dict)
    final: float = Field(ge=0.0, le=1.0)


@runtime_checkable
class DebuggableRecommender(Protocol):
    """Optional interface for recommenders that expose ranking signals."""

    def recommend_with_signals(
        self,
        occasion: str,
        limit: int,
    ) -> list[tuple[ScoredProduct, RecommendationSignals]]:
        """Return ranked products alongside their score breakdowns."""
        ...


class Recommender(ABC):
    """Replaceable interface for occasion-based product recommendation."""

    name = "recommender"

    @abstractmethod
    def recommend(self, occasion: str, limit: int) -> list[ScoredProduct]:
        """Return the highest-ranked products relevant to an occasion."""
        raise NotImplementedError
