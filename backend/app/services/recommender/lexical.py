"""BM25 occasion recommender using the Module 8 occasion resolver."""

from app.services.catalog import Catalog
from app.services.occasion_resolver import OccasionResolver
from app.services.recommender.base import Recommender, ScoredProduct
from app.services.search.lexical_index import LexicalIndex
from app.services.search.query_builder import build_query_tokens


class LexicalRecommender(Recommender):
    """Rank catalog products by BM25 over occasion-aware query tokens."""

    name = "bm25"

    def __init__(
        self,
        resolver: OccasionResolver,
        index: LexicalIndex,
        catalog: Catalog,
    ) -> None:
        """Create a lexical recommender with resolver, index, and catalog."""
        self._resolver = resolver
        self._index = index
        self._catalog = catalog

    def recommend(self, occasion: str, limit: int) -> list[ScoredProduct]:
        """Resolve an occasion, build query tokens, and return BM25 hits."""
        profile = self._resolver.resolve(occasion)
        query_tokens = build_query_tokens(profile, occasion)
        hits = self._index.search(query_tokens, limit)
        results: list[ScoredProduct] = []

        for hit in hits:
            product = self._catalog.get_by_id(hit.product_id)
            if product is None:
                continue
            matched_terms = hit.matched_terms[:4]
            reasons = [
                f"Matched: {', '.join(matched_terms)}"
            ] if matched_terms else []
            results.append(
                ScoredProduct(
                    product=product,
                    score=hit.score,
                    reasons=reasons,
                )
            )
        return results
