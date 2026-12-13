"""Dense cosine-similarity occasion recommender."""

from app.schemas.occasion import OccasionProfile
from app.services.catalog import Catalog
from app.services.occasion_resolver import OccasionResolver
from app.services.recommender.base import Recommender, ScoredProduct
from app.services.search.semantic_index import SemanticIndexProtocol


def build_dense_query(profile: OccasionProfile, raw_query: str) -> str:
    """Build a natural-language dense query from a resolved profile."""
    if profile.matched_by == "none":
        return raw_query
    keywords = " ".join(profile.keywords)
    return f"{profile.name}. {profile.description}. {keywords}"


class DenseRecommender(Recommender):
    """Rank catalog products by semantic cosine similarity."""

    name = "dense"

    def __init__(
        self,
        resolver: OccasionResolver,
        index: SemanticIndexProtocol,
        catalog: Catalog,
        min_similarity: float,
    ) -> None:
        """Create a dense recommender with its resolver and index."""
        self._resolver = resolver
        self._index = index
        self._catalog = catalog
        self._min_similarity = min_similarity

    def recommend(self, occasion: str, limit: int) -> list[ScoredProduct]:
        """Return products above the configured similarity threshold."""
        profile = self._resolver.resolve(occasion)
        query = build_dense_query(profile, occasion)
        hits = self._index.search(query, limit)
        results: list[ScoredProduct] = []
        for hit in hits:
            if hit.similarity < self._min_similarity:
                continue
            product = self._catalog.get_by_id(hit.product_id)
            if product is None:
                continue
            score = max(0.0, min(1.0, hit.similarity))
            results.append(
                ScoredProduct(
                    product=product,
                    score=score,
                    reasons=[f"Semantic match ({score:.2f})"],
                )
            )
        return results
