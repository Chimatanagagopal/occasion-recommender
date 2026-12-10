"""Health check route definitions."""

from fastapi import APIRouter

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
async def health_check() -> dict[str, str]:
    """Return a basic service health response."""
    return {"status": "ok"}
