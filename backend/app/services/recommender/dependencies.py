"""Cached dependency for the active recommendation implementation."""

from functools import lru_cache

from app.services.catalog import get_catalog
from app.services.recommender.base import Recommender
from app.services.recommender.placeholder import PlaceholderRecommender


@lru_cache(maxsize=1)
def get_recommender() -> Recommender:
    """Return the cached recommender implementation."""
    return PlaceholderRecommender(get_catalog())
