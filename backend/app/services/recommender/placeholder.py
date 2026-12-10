"""Placeholder recommendation engine implementation."""

from app.schemas.product import Product


class PlaceholderRecommender:
    """Return no recommendations until the engine is implemented."""

    def recommend(self, occasion: str, products: list[Product]) -> list[Product]:
        """Return an empty list as a temporary engine behavior."""
        return []
