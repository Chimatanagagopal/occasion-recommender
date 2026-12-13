"""Pydantic models for occasion knowledge and resolved profiles."""

from typing import Literal

from pydantic import BaseModel, Field, computed_field


class OccasionEntry(BaseModel):
    """One occasion in the merchandising knowledge file.

    category_boosts is an optional merchandising override: later retrieval
    modules may also infer category fit automatically when it is empty.
    """

    name: str
    featured: bool = False
    aliases: list[str] = Field(default_factory=list)
    description: str
    keywords: list[str] = Field(default_factory=list)
    category_boosts: dict[str, float] = Field(
        default_factory=dict,
        description="Optional category-label weights from 0.0 to 1.0.",
    )


class OccasionProfile(BaseModel):
    """Resolved occasion information used by retrieval and query modules."""

    name: str
    matched_by: Literal[
        "exact", "alias", "fuzzy", "contains", "semantic", "none"
    ]
    confidence: float = Field(ge=0.0, le=1.0)
    matched_text: str
    description: str
    keywords: list[str]
    category_boosts: dict[str, float]
    alternatives: list[str] = Field(default_factory=list)

    @computed_field
    @property
    def search_text(self) -> str:
        """Combine description and keywords for downstream retrieval queries."""
        return " ".join([self.description, *self.keywords]).strip()
