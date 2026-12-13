"""Health check route definitions."""

from fastapi import APIRouter, Depends, Request

from app.core.config import Settings, get_settings
from app.services.catalog import Catalog, get_catalog
from app.services.recommender.base import Recommender
from app.services.recommender.dependencies import get_recommender

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
async def health_check(
    request: Request,
    catalog: Catalog = Depends(get_catalog),
    recommender: Recommender = Depends(get_recommender),
    settings: Settings = Depends(get_settings),
) -> dict[str, str | int | bool | None]:
    """Return service status and the active catalog/recommender metadata."""
    semantic_index = request.app.state.semantic_index
    unavailable_reason = semantic_index.unavailable_reason
    if (
        settings.recommender_backend == "dense"
        and not semantic_index.available
        and unavailable_reason
    ):
        unavailable_reason = (
            "Dense recommender unavailable; fell back to BM25: "
            f"{unavailable_reason}"
        )
    return {
        "status": "ok",
        "catalog_size": len(catalog.get_all()),
        "recommender_name": recommender.name,
        "version": settings.app_version,
        "embedding_model": settings.embedding_model,
        "vector_backend": semantic_index.vector_backend,
        "semantic_available": semantic_index.available,
        "degraded_reason": unavailable_reason,
        "embeddings_source": semantic_index.embeddings_source,
    }
