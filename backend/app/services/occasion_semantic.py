"""Semantic fallback for occasion text that lexical matching cannot resolve."""

from collections.abc import Callable

import numpy as np

from app.schemas.occasion import OccasionEntry, OccasionProfile
from app.services.embeddings.embedder import Embedder


class SemanticOccasionFallback:
    """Resolve unmatched occasion queries by cosine similarity.

    Occasion vectors are embedded once on the first semantic lookup and cached
    in memory. An unavailable embedder simply disables this optional fallback.
    """

    def __init__(
        self,
        occasions: list[OccasionEntry],
        embedder: Embedder,
        threshold: float = 0.40,
        is_available: Callable[[], bool] | None = None,
    ) -> None:
        """Store occasion entries and the shared semantic-index embedder."""
        self._occasions = occasions
        self._embedder = embedder
        self._threshold = threshold
        self._is_available = is_available or (lambda: True)
        self._occasion_vectors: np.ndarray | None = None
        self._degraded = False

    @property
    def is_available(self) -> bool:
        """Report whether the shared embedder is available for fallback."""
        return not self._degraded and self._is_available()

    def _texts(self) -> list[str]:
        """Build one natural-language embedding text per occasion."""
        return [
            " ".join([entry.name, entry.description, *entry.keywords])
            for entry in self._occasions
        ]

    def _load_occasion_vectors(self) -> np.ndarray | None:
        """Lazily embed and retain the occasion vectors."""
        if self._occasion_vectors is not None:
            return self._occasion_vectors
        if self._degraded or not self._is_available():
            return None
        try:
            vectors = np.asarray(
                self._embedder.embed(self._texts()),
                dtype=np.float32,
            )
            if vectors.shape != (
                len(self._occasions),
                self._embedder.dimension,
            ):
                self._degraded = True
                return None
            norms = np.linalg.norm(vectors, axis=1, keepdims=True)
            self._occasion_vectors = np.divide(
                vectors,
                norms,
                out=np.zeros_like(vectors),
                where=norms > 0.0,
            )
        except Exception:
            self._degraded = True
            return None
        return self._occasion_vectors

    def resolve_fallback(
        self,
        normalised_query: str,
        raw_query: str,
    ) -> OccasionProfile | None:
        """Return a semantic profile above threshold, else defer to generic."""
        vectors = self._load_occasion_vectors()
        if vectors is None or not self._occasions:
            return None
        try:
            query_vector = np.asarray(
                self._embedder.embed([raw_query]),
                dtype=np.float32,
            )
            if query_vector.shape != (1, self._embedder.dimension):
                return None
            query_norm = float(np.linalg.norm(query_vector[0]))
            if query_norm <= 0.0:
                return None
            similarities = vectors @ (query_vector[0] / query_norm)
            if not np.all(np.isfinite(similarities)):
                return None
        except Exception:
            return None

        ranked_indices = np.argsort(-similarities, kind="stable")
        best_index = int(ranked_indices[0])
        similarity = float(similarities[best_index])
        if similarity < self._threshold:
            return None

        entry = self._occasions[best_index]
        alternatives = [
            self._occasions[int(index)].name
            for index in ranked_indices[1:3]
        ]
        return OccasionProfile(
            name=entry.name,
            matched_by="semantic",
            confidence=min(0.9, max(0.0, similarity)),
            matched_text=normalised_query,
            description=entry.description,
            keywords=entry.keywords,
            category_boosts=entry.category_boosts,
            exclusive=entry.exclusive,
            related=entry.related,
            alternatives=alternatives,
        )
