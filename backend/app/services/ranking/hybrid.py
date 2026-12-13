"""Hybrid lexical, semantic, and category-based product ranking."""

import logging
import re
from dataclasses import dataclass
from time import perf_counter

import numpy as np

from app.core.config import Settings
from app.schemas.occasion import OccasionEntry, OccasionProfile
from app.schemas.product import Product
from app.services.catalog import Catalog
from app.services.occasions import normalize_occasion_text
from app.services.occasion_resolver import OccasionResolver
from app.services.recommender.base import (
    RecommendationSignals,
    Recommender,
    ScoredProduct,
)
from app.services.recommender.dense import build_dense_query
from app.services.search.lexical_index import LexicalIndex
from app.services.search.query_builder import build_query_tokens
from app.services.search.semantic_index import SemanticIndexProtocol
from app.utils.text import tokenize

logger = logging.getLogger(__name__)

_CELEBRATION_FORMS = frozenset(
    {"celebrate", "celebration", "celebrations", "celebrating", "celebrated"}
)
_WORD_PATTERN = re.compile(r"[^\W_]+(?:['’][^\W_]+)?", re.UNICODE)


def _generic_token_key(token: str) -> str:
    """Unify common celebration inflections for generic-term comparisons."""
    return "celebrate" if token in _CELEBRATION_FORMS else token


@dataclass(slots=True)
class _Candidate:
    """Internal candidate state during hybrid score calculation."""

    product: Product
    embedding: np.ndarray | None
    lexical: float
    dense: float
    category_fit: float
    title_match: float
    penalties: dict[str, float]
    final: float


class HybridRecommender(Recommender):
    """Fuse lexical, dense, category, and title signals with MMR diversity."""

    name = "hybrid"

    def __init__(
        self,
        resolver: OccasionResolver,
        lexical_index: LexicalIndex,
        semantic_index: SemanticIndexProtocol,
        catalog: Catalog,
        settings: Settings,
        occasions: list[OccasionEntry] | None = None,
    ) -> None:
        """Configure the ranking pipeline and its shared retrieval indexes."""
        self._resolver = resolver
        self._lexical_index = lexical_index
        self._semantic_index = semantic_index
        self._catalog = catalog
        self._settings = settings
        self._occasions = occasions or resolver.occasions
        self._generic_tokens = {
            _generic_token_key(token)
            for token in tokenize(" ".join(settings.generic_terms))
        }

    def recommend(self, occasion: str, limit: int) -> list[ScoredProduct]:
        """Return ranked products without exposing internal signal details."""
        return [
            result
            for result, _signals in self.recommend_with_signals(occasion, limit)
        ]

    def recommend_with_signals(
        self,
        occasion: str,
        limit: int,
    ) -> list[tuple[ScoredProduct, RecommendationSignals]]:
        """Rank products and return the signal breakdown used for each score."""
        started_at = perf_counter()
        profile = self._resolver.resolve(occasion)
        semantic_available = self._semantic_index.available
        query_text = build_dense_query(profile, occasion)
        query_tokens = build_query_tokens(profile, occasion)
        product_by_id = {
            str(product.product_id): product
            for product in self._catalog.get_all()
            if product.product_id is not None
        }

        lexical_hits = self._lexical_index.search(
            query_tokens,
            len(product_by_id),
        )
        lexical_by_id = {
            hit.product_id: hit.raw_score for hit in lexical_hits
        }
        lexical_candidates = [
            hit.product_id for hit in lexical_hits[: self._settings.candidate_pool]
        ]

        product_ids: list[str] = []
        product_vectors = np.empty((0, 0), dtype=np.float32)
        query_vector: np.ndarray | None = None
        vector_by_id: dict[str, np.ndarray] = {}
        dense_candidates: list[str] = []
        similarities: dict[str, float] = {}
        category_centroids: dict[str, np.ndarray] = {}
        if semantic_available:
            query_vector = self._normalize_vector(
                self._semantic_index.embed_query(query_text)
            )
            product_ids = self._semantic_index.get_product_ids()
            product_vectors = self._normalize_rows(
                self._semantic_index.get_product_embeddings()
            )
            if len(product_ids) == len(product_vectors):
                vector_by_id = dict(zip(product_ids, product_vectors))
                similarities = {
                    identifier: float(np.dot(query_vector, vector))
                    for identifier, vector in vector_by_id.items()
                }
            category_centroids = self._semantic_index.get_category_centroids()
            dense_hits = self._semantic_index.search(
                query_text,
                self._settings.candidate_pool,
            )
            dense_candidates = [hit.product_id for hit in dense_hits]

            if (
                profile.matched_by == "none"
                and (
                    not similarities
                    or max(similarities.values())
                    < self._settings.unknown_min_similarity
                )
            ):
                self._log_latency(started_at, 0)
                return []

        manual_candidates = self._manual_boost_candidates(profile)
        candidate_ids = set(lexical_candidates)
        candidate_ids.update(dense_candidates)
        candidate_ids.update(manual_candidates)

        lexical_max = max(
            (lexical_by_id.get(identifier, 0.0) for identifier in candidate_ids),
            default=0.0,
        )
        category_auto_scores = (
            self._auto_category_scores(query_vector, category_centroids)
            if query_vector is not None
            else {}
        )
        generic_profile = profile.matched_by == "none"
        weights = self._normalized_weights(semantic_available)
        candidates: list[_Candidate] = []

        for identifier in candidate_ids:
            product = product_by_id.get(identifier)
            if product is None:
                continue
            lexical = (
                max(0.0, lexical_by_id.get(identifier, 0.0) / lexical_max)
                if lexical_max > 0.0
                else 0.0
            )
            similarity = similarities.get(identifier, 0.0)
            dense = (
                self._dense_score(similarity)
                if semantic_available
                else 0.0
            )
            category_fit = self._category_fit(
                product,
                profile,
                category_auto_scores,
                semantic_available,
            )
            title_match = (
                1.0
                if not generic_profile
                and self._title_matches_occasion(product.title, profile)
                else 0.0
            )
            base_score = (
                weights["dense"] * dense
                + weights["lexical"] * lexical
                + weights["category"] * category_fit
                + weights["title"] * title_match
            )
            penalties = self._penalties(product, profile)
            final_score = float(np.clip(
                base_score * float(np.prod(list(penalties.values()) or [1.0])),
                0.0,
                1.0,
            ))
            if final_score < self._settings.min_final_score:
                continue
            candidates.append(
                _Candidate(
                    product=product,
                    embedding=vector_by_id.get(identifier),
                    lexical=float(np.clip(lexical, 0.0, 1.0)),
                    dense=float(np.clip(dense, 0.0, 1.0)),
                    category_fit=float(np.clip(category_fit, 0.0, 1.0)),
                    title_match=title_match,
                    penalties=penalties,
                    final=final_score,
                )
            )

        ranked = sorted(
            candidates,
            key=lambda candidate: (-candidate.final, str(candidate.product.product_id)),
        )[: self._settings.candidate_pool]
        selected = self._select_mmr(ranked, limit)
        results = [
            (
                ScoredProduct(
                    product=candidate.product,
                    score=candidate.final,
                    reasons=self._reasons(
                        candidate,
                        profile,
                        occasion,
                        query_tokens,
                    ),
                ),
                RecommendationSignals(
                    lexical=candidate.lexical,
                    dense=candidate.dense,
                    category_fit=candidate.category_fit,
                    title_match=candidate.title_match,
                    penalties=candidate.penalties,
                    final=candidate.final,
                ),
            )
            for candidate in selected
        ]
        self._log_latency(started_at, len(results))
        return results

    def _title_matches_occasion(
        self,
        title: str,
        profile: OccasionProfile,
    ) -> bool:
        """Match a full occasion-name or sufficiently long alias phrase."""
        normalized_title = normalize_occasion_text(title)
        phrases = [profile.name]
        resolved_name = normalize_occasion_text(profile.name)
        for entry in self._occasions:
            if normalize_occasion_text(entry.name) == resolved_name:
                phrases.extend(
                    alias
                    for alias in entry.aliases
                    if len(normalize_occasion_text(alias)) >= 4
                )
                break

        for phrase in phrases:
            normalized_phrase = normalize_occasion_text(phrase)
            if not normalized_phrase:
                continue
            pattern = (
                rf"(?<![a-z0-9]){re.escape(normalized_phrase)}(?![a-z0-9])"
            )
            if re.search(pattern, normalized_title):
                return True
        return False

    def _manual_boost_candidates(self, profile: OccasionProfile) -> set[str]:
        """Return all products in categories with a strong manual occasion boost."""
        if profile.matched_by == "none":
            return set()
        boosted_categories = {
            category
            for category, score in profile.category_boosts.items()
            if score >= 0.7
        }
        return {
            str(product.product_id)
            for product in self._catalog.get_all()
            if product.product_id is not None
            and (product.vendor_category_desc or "General") in boosted_categories
        }

    def _normalized_weights(self, semantic_available: bool) -> dict[str, float]:
        """Normalize active fusion weights, excluding dense in degraded mode."""
        weights = {
            "dense": self._settings.w_dense if semantic_available else 0.0,
            "lexical": self._settings.w_lex,
            "category": self._settings.w_category,
            "title": self._settings.w_title,
        }
        total = sum(weights.values())
        if total <= 0.0:
            active = [name for name, value in weights.items() if value == 0.0]
            if not semantic_available:
                active = ["lexical", "category", "title"]
            return {name: 1.0 / len(active) if name in active else 0.0 for name in weights}
        return {name: value / total for name, value in weights.items()}

    def _category_fit(
        self,
        product: Product,
        profile: OccasionProfile,
        auto_scores: dict[str, float],
        semantic_available: bool,
    ) -> float:
        """Prefer manual category boosts, otherwise use semantic category fit."""
        category = product.vendor_category_desc or "General"
        if category in profile.category_boosts:
            return profile.category_boosts[category]
        if semantic_available:
            return auto_scores.get(category, 0.0)
        return 0.0

    def _auto_category_scores(
        self,
        query_vector: np.ndarray,
        centroids: dict[str, np.ndarray],
    ) -> dict[str, float]:
        """Min-max scale query/category cosine similarities to the configured cap."""
        if not centroids:
            return {}
        similarities = {
            category: float(np.dot(query_vector, self._normalize_vector(vector)))
            for category, vector in centroids.items()
        }
        minimum = min(similarities.values())
        maximum = max(similarities.values())
        if maximum - minimum <= 1e-8:
            return {
                category: self._settings.auto_category_cap
                for category in similarities
            }
        scale = self._settings.auto_category_cap / (maximum - minimum)
        return {
            category: (similarity - minimum) * scale
            for category, similarity in similarities.items()
        }

    def _dense_score(self, similarity: float) -> float:
        """Map cosine similarity from the configured interval to zero through one."""
        scaled = (similarity - self._settings.dense_floor) / (
            self._settings.dense_ceil - self._settings.dense_floor
        )
        return float(np.clip(scaled, 0.0, 1.0))

    def _penalties(
        self,
        product: Product,
        profile: OccasionProfile,
    ) -> dict[str, float]:
        """Return multiplicative factors for festival conflicts and quality."""
        penalties: dict[str, float] = {}
        if (
            profile.matched_by != "none"
            and self._has_exclusive_conflict(product.title, profile)
        ):
            penalties["conflict"] = self._settings.conflict_penalty
        if (
            profile.matched_by != "none"
            and self._has_named_other_occasion(product.title, profile)
        ):
            penalties["named_other"] = self._settings.named_other_penalty
        if product.low_quality:
            penalties["low_quality"] = self._settings.low_quality_penalty
        if product.stock == 0:
            penalties["out_of_stock"] = self._settings.out_of_stock_penalty
        return penalties

    def _has_exclusive_conflict(
        self,
        title: str,
        profile: OccasionProfile,
    ) -> bool:
        """Check whole-word exclusive occasion names and aliases in the title."""
        normalized_title = normalize_occasion_text(title)
        resolved_name = normalize_occasion_text(profile.name)
        for entry in self._occasions:
            if not entry.exclusive or normalize_occasion_text(entry.name) == resolved_name:
                continue
            for phrase in [entry.name, *entry.aliases]:
                normalized_phrase = normalize_occasion_text(phrase)
                if len(normalized_phrase) < 4:
                    continue
                pattern = (
                    rf"(?<![a-z0-9]){re.escape(normalized_phrase)}(?![a-z0-9])"
                )
                if re.search(pattern, normalized_title):
                    return True
        return False

    def _has_named_other_occasion(
        self,
        title: str,
        profile: OccasionProfile,
    ) -> bool:
        """Find another unrelated, non-exclusive occasion name in the title."""
        normalized_title = normalize_occasion_text(title)
        resolved_name = normalize_occasion_text(profile.name)
        related_names = {
            normalize_occasion_text(name) for name in profile.related
        }
        for entry in self._occasions:
            occasion_name = normalize_occasion_text(entry.name)
            if (
                entry.exclusive
                or occasion_name == resolved_name
                or occasion_name in related_names
            ):
                continue
            if len(occasion_name) < 4:
                continue
            pattern = rf"(?<![a-z0-9]){re.escape(occasion_name)}(?![a-z0-9])"
            if re.search(pattern, normalized_title):
                return True
        return False

    def _reasons(
        self,
        candidate: _Candidate,
        profile: OccasionProfile,
        raw_query: str,
        query_tokens: list[str],
    ) -> list[str]:
        """Build a concise ordered explanation without generic match terms."""
        reason_occasion = (
            raw_query.strip() if profile.matched_by == "none" else profile.name
        )
        display_occasion = self._reason_fragment(reason_occasion) or "occasion"
        reasons: list[str] = []
        if candidate.category_fit >= 0.6:
            category = candidate.product.vendor_category_desc or "General"
            reasons.append(
                f"Fits {display_occasion}: {category} category"
            )
        if candidate.title_match:
            reasons.append(f"Named for {display_occasion}")
        if candidate.dense >= 0.6:
            reasons.append(f"Close in meaning to {display_occasion}")

        product_tokens = set(
            tokenize(
                " ".join(
                    (
                        candidate.product.title,
                        candidate.product.description,
                        candidate.product.vendor_category_desc or "",
                        candidate.product.brand or "",
                    )
                )
            )
        )
        matched_terms = list(
            dict.fromkeys(
                token
                for token in query_tokens
                if (
                    _generic_token_key(token) not in self._generic_tokens
                    and token in product_tokens
                )
            )
        )[:3]
        if matched_terms:
            reasons.append(f"Matches: {', '.join(matched_terms)}")
        if not reasons:
            reasons.append(f"Loosely related to {display_occasion}")
        return reasons[:3]

    def _reason_fragment(self, text: str) -> str:
        """Remove stopwords and generic terms from occasion-name fragments."""
        def retain_or_remove(match: re.Match[str]) -> str:
            tokens = tokenize(match.group())
            if not tokens or any(
                _generic_token_key(token) in self._generic_tokens for token in tokens
            ):
                return ""
            return match.group()

        cleaned = _WORD_PATTERN.sub(retain_or_remove, text)
        return " ".join(cleaned.split()).strip(" ,:-")

    def _select_mmr(
        self,
        candidates: list[_Candidate],
        limit: int,
    ) -> list[_Candidate]:
        """Greedily select high-scoring candidates while reducing near-duplicates."""
        remaining = list(candidates)
        selected: list[_Candidate] = []
        while remaining and len(selected) < limit:
            def mmr(candidate: _Candidate) -> float:
                similarities = [
                    self._embedding_similarity(candidate.embedding, chosen.embedding)
                    for chosen in selected
                ]
                maximum_similarity = max(similarities, default=0.0)
                candidate_category = (
                    candidate.product.vendor_category_desc or "General"
                )
                repeated_category_count = sum(
                    (chosen.product.vendor_category_desc or "General")
                    == candidate_category
                    for chosen in selected
                )
                return (
                    candidate.final
                    - self._settings.mmr_lambda * maximum_similarity
                    - self._settings.category_repeat_penalty
                    * repeated_category_count
                )

            winner = min(
                remaining,
                key=lambda candidate: (
                    -mmr(candidate),
                    -candidate.final,
                    str(candidate.product.product_id),
                ),
            )
            selected.append(winner)
            remaining.remove(winner)
        return selected

    @staticmethod
    def _embedding_similarity(
        left: np.ndarray | None,
        right: np.ndarray | None,
    ) -> float:
        """Return cosine similarity for available normalized vectors."""
        if left is None or right is None:
            return 0.0
        return float(np.clip(np.dot(left, right), -1.0, 1.0))

    @staticmethod
    def _normalize_vector(vector: np.ndarray) -> np.ndarray:
        """Return one normalized float32 embedding vector."""
        normalized = np.asarray(vector, dtype=np.float32).reshape(-1)
        norm = float(np.linalg.norm(normalized))
        if norm <= 0.0:
            return normalized
        return normalized / norm

    @classmethod
    def _normalize_rows(cls, vectors: np.ndarray) -> np.ndarray:
        """Normalize a matrix of vectors without modifying its source."""
        matrix = np.asarray(vectors, dtype=np.float32).copy()
        if matrix.ndim != 2:
            return np.empty((0, 0), dtype=np.float32)
        norms = np.linalg.norm(matrix, axis=1, keepdims=True)
        np.divide(matrix, norms, out=matrix, where=norms > 0.0)
        return matrix

    @staticmethod
    def _log_latency(started_at: float, result_count: int) -> None:
        """Log ranking time without including user-provided query text."""
        logger.info(
            "Hybrid recommendation completed duration_ms=%.2f results=%d",
            (perf_counter() - started_at) * 1000,
            result_count,
        )
