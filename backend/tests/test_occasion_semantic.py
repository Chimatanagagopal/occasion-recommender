"""Tests for semantic occasion resolution and fallback behavior."""

import json
from pathlib import Path

import numpy as np

from app.schemas.occasion import OccasionProfile
from app.services.occasion_resolver import OccasionResolver, get_occasion_resolver
from app.services.occasion_semantic import SemanticOccasionFallback
from app.services.occasions import load_occasions


class OccasionEmbedder:
    """Small deterministic embedder for semantic fallback tests."""

    name = "occasion-test"
    dimension = 3

    def __init__(self) -> None:
        self.calls: list[list[str]] = []
        self.unavailable = False

    def embed(self, texts: list[str]) -> np.ndarray:
        """Map occasion-specific words to predictable normalized vectors."""
        self.calls.append(texts)
        if self.unavailable:
            raise RuntimeError("model unavailable")
        vectors = []
        for text in texts:
            normalized = text.casefold()
            if "wedding" in normalized or "vows" in normalized:
                vectors.append([1.0, 0.0, 0.0])
            elif "birthday" in normalized:
                vectors.append([0.0, 1.0, 0.0])
            elif "completely unknown" in normalized:
                vectors.append([1.0, 1.0, 1.0])
            else:
                vectors.append([0.0, 0.0, 1.0])
        return np.asarray(vectors, dtype=np.float32)


def _knowledge_file(tmp_path: Path) -> Path:
    """Write occasion entries for semantic resolution."""
    data = {
        "version": 1,
        "generic": {
            "name": "Gift",
            "description": "A general gift",
            "keywords": ["gift"],
            "category_boosts": {},
        },
        "occasions": [
            {
                "name": name,
                "featured": False,
                "aliases": aliases,
                "description": f"Gift ideas for {name}",
                "keywords": [name.casefold()],
                "category_boosts": {},
            }
            for name, aliases in (
                ("Wedding", ["marriage"]),
                ("Birthday", ["bday"]),
                ("Retirement", ["retire"]),
            )
        ],
    }
    path = tmp_path / "occasions.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_semantic_fallback_resolves_above_threshold_and_caches_matrix(
    tmp_path: Path,
) -> None:
    """The nearest occasion is returned with two alternatives."""
    path = _knowledge_file(tmp_path)
    knowledge = load_occasions(path)
    embedder = OccasionEmbedder()
    fallback = SemanticOccasionFallback(
        knowledge.occasions,
        embedder,
        threshold=0.4,
    )

    profile = fallback.resolve_fallback(
        "meaningful celebration with vows",
        "A meaningful celebration with vows",
    )
    second_profile = fallback.resolve_fallback(
        "a celebration with vows",
        "A celebration with vows",
    )

    assert profile is not None
    assert profile.name == "Wedding"
    assert profile.matched_by == "semantic"
    assert profile.confidence == 0.9
    assert profile.alternatives == ["Birthday", "Retirement"]
    assert second_profile is not None
    assert len(embedder.calls) == 3
    assert len(embedder.calls[0]) == 3


def test_semantic_fallback_returns_none_below_threshold(tmp_path: Path) -> None:
    """A low-similarity query is left for the generic resolver profile."""
    knowledge = load_occasions(_knowledge_file(tmp_path))
    fallback = SemanticOccasionFallback(
        knowledge.occasions,
        OccasionEmbedder(),
        threshold=0.8,
    )

    assert fallback.resolve_fallback("unrelated", "completely unknown") is None


def test_semantic_fallback_silently_handles_degraded_embedder(
    tmp_path: Path,
) -> None:
    """An unavailable embedder disables semantic matching without raising."""
    knowledge = load_occasions(_knowledge_file(tmp_path))
    embedder = OccasionEmbedder()
    embedder.unavailable = True
    fallback = SemanticOccasionFallback(knowledge.occasions, embedder)

    assert fallback.resolve_fallback("unknown", "unknown") is None
    assert fallback.is_available is False


def test_resolver_skips_fallback_for_exact_alias(tmp_path: Path) -> None:
    """Known aliases resolve before semantic fallback is invoked."""
    class FallbackSpy:
        called = False

        def resolve_fallback(
            self,
            normalised_query: str,
            raw_query: str,
        ) -> OccasionProfile | None:
            self.called = True
            return None

    path = _knowledge_file(tmp_path)
    fallback = FallbackSpy()
    resolver = OccasionResolver(path, fallback=fallback)

    result = resolver.resolve("bday")

    assert result.name == "Birthday"
    assert result.matched_by == "alias"
    assert fallback.called is False


def test_resolver_uses_semantic_fallback(tmp_path: Path) -> None:
    """Resolver returns semantic match after lexical matching has no result."""
    path = _knowledge_file(tmp_path)
    knowledge = load_occasions(path)
    fallback = SemanticOccasionFallback(
        knowledge.occasions,
        OccasionEmbedder(),
        threshold=0.4,
    )
    resolver = OccasionResolver(path, fallback=fallback)

    result = resolver.resolve("a thoughtful gift exchange with vows")

    assert result.name == "Wedding"
    assert result.matched_by == "semantic"


def test_global_resolver_cache_can_be_cleared() -> None:
    """The process-cached resolver exposes its cache reset for test isolation."""
    get_occasion_resolver.cache_clear()
    assert get_occasion_resolver.cache_info().currsize == 0

