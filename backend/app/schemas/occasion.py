"""Pydantic models for occasion knowledge and resolved profiles."""

from typing import Literal

from pydantic import BaseModel, Field, computed_field


class OccasionEntry(BaseModel):
    """One occasion in the merchandising knowledge file.

    Category boosts provide merchandising overrides; related occasions exempt
    each other from the named-for penalty.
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
    exclusive: bool = False
    related: list[str] = Field(default_factory=list)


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
    exclusive: bool = False
    related: list[str] = Field(default_factory=list)
    alternatives: list[str] = Field(default_factory=list)

    @computed_field
    @property
    def search_text(self) -> str:
        """Combine description and keywords for downstream retrieval queries."""
        return " ".join([self.description, *self.keywords]).strip()
