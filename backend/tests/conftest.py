"""Shared offline settings and dependency-cache isolation for tests."""

import os
from collections.abc import Iterator
from pathlib import Path

import pytest


BACKEND_ROOT = Path(__file__).resolve().parents[1]
os.environ.update(
    {
        "OCCASION_RECOMMENDER_TESTING": "1",
        "VECTOR_BACKEND": "faiss",
        "PINECONE_API_KEY": "",
        "RECOMMENDER_BACKEND": "hybrid",
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
        "CATALOG_PATH": str(BACKEND_ROOT / "data" / "products.json"),
        "CATEGORY_LABELS_PATH": str(BACKEND_ROOT / "data" / "category_labels.json"),
        "OCCASIONS_PATH": str(BACKEND_ROOT / "data" / "occasions.json"),
    }
)


@pytest.fixture(autouse=True)
def clear_application_caches() -> Iterator[None]:
    """Prevent settings and service singletons from leaking between tests."""
    from app.core.config import get_settings
    from app.services.catalog import get_catalog
    from app.services.occasion_resolver import get_occasion_resolver
    from app.services.recommender.dependencies import get_recommender
    from app.services.search.lexical_index import get_lexical_index
    from app.services.search.semantic_index import get_semantic_index

    cached_dependencies = (
        get_settings,
        get_catalog,
        get_occasion_resolver,
        get_recommender,
        get_lexical_index,
        get_semantic_index,
    )
    for dependency in cached_dependencies:
        dependency.cache_clear()

    yield

    for dependency in cached_dependencies:
        dependency.cache_clear()
