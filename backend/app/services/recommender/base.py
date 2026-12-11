"""Abstract recommendation interface and scored result schema."""

from abc import ABC, abstractmethod

from pydantic import BaseModel, Field

from app.schemas.product import Product


class ScoredProduct(BaseModel):
    """A product result with a bounded relevance score and match reasons."""

    product: Product
    score: float = Field(ge=0.0, le=1.0)
    reasons: list[str]


class Recommender(ABC):
    """Replaceable interface for occasion-based product recommendation."""

    name = "recommender"

    @abstractmethod
    def recommend(self, occasion: str, limit: int) -> list[ScoredProduct]:
        """Return the highest-ranked products relevant to an occasion."""
        raise NotImplementedError
