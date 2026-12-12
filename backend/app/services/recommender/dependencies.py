"""Cached dependency for the active recommendation implementation."""

from functools import lru_cache

from app.core.config import get_settings
from app.services.catalog import get_catalog
from app.services.occasion_resolver import get_occasion_resolver
from app.services.recommender.base import Recommender
from app.services.recommender.lexical import LexicalRecommender
from app.services.recommender.placeholder import PlaceholderRecommender
from app.services.search.lexical_index import get_lexical_index


@lru_cache(maxsize=1)
def get_recommender() -> Recommender:
    """Return the cached recommender implementation."""
    settings = get_settings()
    catalog = get_catalog()
    if settings.recommender_backend == "placeholder":
        return PlaceholderRecommender(catalog)
    return LexicalRecommender(
        resolver=get_occasion_resolver(),
        index=get_lexical_index(),
        catalog=catalog,
    )
