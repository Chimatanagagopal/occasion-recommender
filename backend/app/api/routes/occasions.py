"""Suggested occasion route and JSON-backed occasion loading."""

import json
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.config import Settings, get_settings

router = APIRouter(prefix="/api", tags=["occasions"])


class OccasionsResponse(BaseModel):
    """Suggested occasions for the recommendation interface."""

    occasions: list[str]


@lru_cache(maxsize=8)
def _load_occasions(path: str) -> tuple[str, ...]:
    """Read and validate the configured JSON list of occasion names."""
    with Path(path).open(encoding="utf-8") as occasions_file:
        payload = json.load(occasions_file)
    if not isinstance(payload, list) or not all(
        isinstance(occasion, str) for occasion in payload
    ):
        raise ValueError(f"Occasions file must contain a JSON array of strings: {path}")
    return tuple(payload)


@router.get("/occasions", response_model=OccasionsResponse)
async def list_occasions(
    settings: Settings = Depends(get_settings),
) -> OccasionsResponse:
    """Return the configured occasions for UI suggestion chips."""
    return OccasionsResponse(occasions=list(_load_occasions(settings.occasions_path)))
