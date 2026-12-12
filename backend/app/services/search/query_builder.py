"""Build weighted lexical query tokens from an OccasionProfile."""

from app.schemas.occasion import OccasionProfile
from app.utils.text import tokenize


def build_query_tokens(
    profile: OccasionProfile,
    raw_query: str,
) -> list[str]:
    """Build query tokens, using raw user text only for generic matches."""
    if profile.matched_by == "none":
        return tokenize(raw_query)

    return (
        tokenize(profile.name) * 3
        + tokenize(" ".join(profile.keywords)) * 2
        + tokenize(profile.description)
    )
