"""Interfaces for recommendation engines."""

from typing import Protocol

from app.schemas.product import Product


class Recommender(Protocol):
    """Recommendation engine protocol."""

    def recommend(self, occasion: str, products: list[Product]) -> list[Product]:
        """Return products ranked for an occasion."""
        ...
