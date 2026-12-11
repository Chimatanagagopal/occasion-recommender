"""Token-overlap recommender used until a production engine is available."""

import re

from app.services.catalog import Catalog
from app.services.recommender.base import Recommender, ScoredProduct


def _tokenize(text: str) -> set[str]:
    """Return normalized words, excluding punctuation-only fragments."""
    return {token for token in re.findall(r"[a-z0-9]+", text.casefold()) if len(token) > 1}


class PlaceholderRecommender(Recommender):
    """Score catalog products by the fraction of occasion words they match."""

    name = "token_overlap_placeholder"

    def __init__(self, catalog: Catalog) -> None:
        """Create a recommender backed by the supplied catalog."""
        self._catalog = catalog

    def recommend(self, occasion: str, limit: int) -> list[ScoredProduct]:
        """Return products ranked by the share of occasion tokens matched."""
        occasion_tokens = _tokenize(occasion)
        if not occasion_tokens:
            return []

        scored: list[ScoredProduct] = []
        for product in self._catalog.get_all():
            matches = occasion_tokens & _tokenize(product.searchable_text)
            if matches:
                scored.append(
                    ScoredProduct(
                        product=product,
                        score=len(matches) / len(occasion_tokens),
                        reasons=sorted(matches),
                    )
                )

        scored.sort(key=lambda result: result.score, reverse=True)
        return scored[:limit]
