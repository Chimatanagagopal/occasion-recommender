"""Occasion suggestions and raw query resolution routes."""

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.schemas.occasion import OccasionProfile
from app.services.occasion_resolver import (
    OccasionResolver,
    get_occasion_resolver,
)

router = APIRouter(prefix="/api", tags=["occasions"])


class OccasionsResponse(BaseModel):
    """Suggested occasions for the recommendation interface."""

    occasions: list[str]


@router.get("/occasions", response_model=OccasionsResponse)
async def list_occasions(
    resolver: OccasionResolver = Depends(get_occasion_resolver),
) -> OccasionsResponse:
    """Return the configured occasions for UI suggestion chips."""
    return OccasionsResponse(occasions=resolver.featured_names)


@router.get("/occasions/resolve", response_model=OccasionProfile)
async def resolve_occasion(
    q: str = Query(min_length=1, max_length=100),
    resolver: OccasionResolver = Depends(get_occasion_resolver),
) -> OccasionProfile:
    """Resolve raw text to an occasion profile."""
    stripped = q.strip()
    if not 1 <= len(stripped) <= 100:
        raise HTTPException(
            status_code=422,
            detail="q must contain 1 to 100 characters after stripping.",
        )
    return resolver.resolve(stripped)
