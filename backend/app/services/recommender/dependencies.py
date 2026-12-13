"""Cached dependency for the active recommendation implementation."""

import logging
from functools import lru_cache

from app.core.config import get_settings
from app.services.catalog import get_catalog
from app.services.occasion_resolver import get_occasion_resolver
from app.services.recommender.base import Recommender
from app.services.recommender.dense import DenseRecommender
from app.services.recommender.lexical import LexicalRecommender
from app.services.recommender.placeholder import PlaceholderRecommender
from app.services.ranking.hybrid import HybridRecommender
from app.services.search.lexical_index import get_lexical_index
from app.services.search.semantic_index import get_semantic_index

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def get_recommender() -> Recommender:
    """Return the cached recommender implementation."""
    settings = get_settings()
    catalog = get_catalog()
    if settings.recommender_backend == "placeholder":
        return PlaceholderRecommender(catalog)
    if settings.recommender_backend == "hybrid":
        return HybridRecommender(
            resolver=get_occasion_resolver(),
            lexical_index=get_lexical_index(),
            semantic_index=get_semantic_index(),
            catalog=catalog,
            settings=settings,
        )
    if settings.recommender_backend == "dense":
        semantic_index = get_semantic_index()
        if semantic_index.available:
            return DenseRecommender(
                resolver=get_occasion_resolver(),
                index=semantic_index,
                catalog=catalog,
                min_similarity=settings.dense_min_similarity,
            )
        logger.warning(
            "Dense recommender unavailable; falling back to BM25: %s",
            semantic_index.unavailable_reason,
        )
    return LexicalRecommender(
        resolver=get_occasion_resolver(),
        index=get_lexical_index(),
        catalog=catalog,
    )
