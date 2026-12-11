"""Health check route definitions."""

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.services.catalog import Catalog, get_catalog
from app.services.recommender.base import Recommender
from app.services.recommender.dependencies import get_recommender

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
async def health_check(
    catalog: Catalog = Depends(get_catalog),
    recommender: Recommender = Depends(get_recommender),
    settings: Settings = Depends(get_settings),
) -> dict[str, str | int]:
    """Return service status and the active catalog/recommender metadata."""
    return {
        "status": "ok",
        "catalog_size": len(catalog.get_all()),
        "recommender_name": recommender.name,
        "version": settings.app_version,
    }
