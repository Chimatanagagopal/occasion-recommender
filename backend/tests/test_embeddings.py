"""Offline tests for embeddings, caches, vector search, and dense ranking."""

import json
from pathlib import Path
from typing import Any

import numpy as np

from app.core.config import Settings
from app.schemas.occasion import OccasionProfile
from app.schemas.product import Product
from app.services.catalog import Catalog
from app.services.embeddings.cache import (
    EmbeddingCache,
    QueryEmbeddingCache,
)
from app.services.embeddings.embedder import FakeEmbedder
from app.services.embeddings.product_text import build_embedding_text
from app.services.recommender.dense import DenseRecommender
from app.services.search.semantic_index import SemanticHit, SemanticIndex
from app.services.vector_store.faiss_store import FaissVectorStore


class CountingEmbedder(FakeEmbedder):
    """Fake embedder that records calls."""

    def __init__(self, dimension: int = 8) -> None:
        """Create a counting fake embedder."""
        super().__init__(dimension)
        self.calls = 0

    def embed(self, texts: list[str]) -> np.ndarray:
        """Count calls and delegate to the deterministic implementation."""
        self.calls += 1
        return super().embed(texts)


class FailingEmbedder:
    """Embedder that raises to exercise degraded mode."""

    name = "failing"
    dimension = 8

    def embed(self, texts: list[str]) -> np.ndarray:
        """Raise a model-load error."""
        raise RuntimeError("model load failed")


class StubSemanticIndex:
    """Semantic index that returns configured hits."""

    available = True
    unavailable_reason = None

    def __init__(self, hits: list[SemanticHit]) -> None:
        """Store configured hits."""
        self._hits = hits

    def search(self, text: str, top_k: int) -> list[SemanticHit]:
        """Return configured hits."""
        return self._hits[:top_k]


class StubResolver:
    """Resolver that returns a configured profile."""

    def __init__(self, profile: OccasionProfile) -> None:
        """Store a profile."""
        self._profile = profile

    def resolve(self, query: str) -> OccasionProfile:
        """Return the configured profile."""
        return self._profile


def _settings(tmp_path: Path, **overrides: Any) -> Settings:
    """Build settings for a temporary catalog."""
    return Settings(
        _env_file=None,
        catalog_path=str(tmp_path / "products.json"),
        category_labels_path=str(tmp_path / "labels.json"),
        **overrides,
    )


def _payload(product_id: str, title: str, description: str) -> dict[str, Any]:
    """Create a valid catalog payload."""
    return {
        "id": product_id,
        "categoryId": "cat",
        "name": title,
        "description": description,
        "price": 25,
        "status": "ACTIVE",
        "isApproved": True,
    }


def _catalog(
    tmp_path: Path,
    payloads: list[dict[str, Any]],
) -> tuple[Catalog, Settings]:
    """Write catalog fixtures and return a configured catalog."""
    settings = _settings(tmp_path)
    (tmp_path / "products.json").write_text(
        json.dumps(payloads),
        encoding="utf-8",
    )
    (tmp_path / "labels.json").write_text(
        json.dumps({"cat": "Curated Gifts"}),
        encoding="utf-8",
    )
    return Catalog(settings), settings


def test_fake_embedder_shape_normalisation_and_determinism() -> None:
    """Fake embeddings are deterministic, float32, and L2-normalised."""
    embedder = FakeEmbedder(dimension=16)

    first = embedder.embed(["birthday", "birthday"])
    second = embedder.embed(["birthday", "birthday"])

    assert first.shape == (2, 16)
    assert first.dtype == np.float32
    assert np.allclose(np.linalg.norm(first, axis=1), 1.0)
    assert np.array_equal(first, second)


def test_query_embedding_cache_reuses_lru_entry() -> None:
    """A repeated query embedding uses the cache."""
    embedder = CountingEmbedder()
    cache = QueryEmbeddingCache(embedder, max_size=2)

    first = cache.embed("birthday")
    second = cache.embed("birthday")

    assert embedder.calls == 1
    assert np.array_equal(first, second)


def test_product_embedding_text_format_and_truncation() -> None:
    """Embedding text uses natural-language fields and truncates at 500."""
    product = Product(
        product_id="p",
        title="Birthday Gift",
        vendor_category_desc="Curated Gifts",
        description="A thoughtful present.",
        short_description="Fallback text.",
    )

    text = build_embedding_text(product)

    assert text == "Birthday Gift. Curated Gifts. A thoughtful present."
    truncated = build_embedding_text(
        product.model_copy(update={"title": "x" * 600})
    )
    assert len(truncated) <= 500


def test_disk_cache_reuse_and_catalog_invalidation(tmp_path: Path) -> None:
    """The cache reuses matching catalog data and recomputes changed data."""
    catalog, settings = _catalog(
        tmp_path,
        [_payload("p1", "Birthday Gift", "A thoughtful birthday present.")],
    )
    embedder = CountingEmbedder()
    cache = EmbeddingCache(tmp_path / "cache")

    _, _, first_source = cache.load_or_compute(
        catalog,
        embedder,
        settings.embedding_model,
    )
    _, _, second_source = cache.load_or_compute(
        catalog,
        embedder,
        settings.embedding_model,
    )
    (tmp_path / "products.json").write_text(
        json.dumps(
            [_payload("p1", "Changed Gift", "A thoughtful birthday present.")]
        ),
        encoding="utf-8",
    )
    changed_catalog = Catalog(settings)
    _, _, third_source = cache.load_or_compute(
        changed_catalog,
        embedder,
        settings.embedding_model,
    )

    assert first_source == "computed"
    assert second_source == "cache"
    assert third_source == "computed"
    assert embedder.calls == 2


def test_corrupt_disk_cache_recovers(tmp_path: Path) -> None:
    """A corrupt matrix is recomputed and overwritten."""
    catalog, settings = _catalog(
        tmp_path,
        [_payload("p1", "Birthday Gift", "A thoughtful birthday present.")],
    )
    embedder = CountingEmbedder()
    cache = EmbeddingCache(tmp_path / "cache")
    cache.load_or_compute(catalog, embedder, settings.embedding_model)
    matrix_path = next((tmp_path / "cache").glob("*.npy"))
    matrix_path.write_bytes(b"corrupt")

    _, _, source = cache.load_or_compute(
        catalog,
        embedder,
        settings.embedding_model,
    )

    assert source == "computed"
    assert embedder.calls == 2


def test_faiss_store_nearest_first_and_top_k() -> None:
    """Faiss returns the nearest vector first and respects top_k."""
    store = FaissVectorStore(dimension=2)
    store.upsert(
        ["left", "right"],
        np.array([[1.0, 0.0], [0.0, 1.0]], dtype=np.float32),
    )

    hits = store.query(np.array([0.9, 0.1], dtype=np.float32), top_k=1)

    assert [hit.id for hit in hits] == ["left"]
    assert store.count() == 2


def test_semantic_index_degraded_mode(tmp_path: Path) -> None:
    """A model-load failure leaves the semantic index unavailable."""
    catalog, _ = _catalog(
        tmp_path,
        [_payload("p1", "Birthday Gift", "A thoughtful birthday present.")],
    )

    index = SemanticIndex(
        catalog=catalog,
        embedder=FailingEmbedder(),
        cache_dir=str(tmp_path / "cache"),
        query_cache_size=2,
    )

    assert index.available is False
    assert index.unavailable_reason is not None
    assert index.search("birthday", 5) == []


def test_semantic_index_exposes_cached_product_vectors_and_centroids(
    tmp_path: Path,
) -> None:
    """Hybrid consumers reuse the index matrix and its category centroid."""
    catalog, _ = _catalog(
        tmp_path,
        [_payload("p1", "Birthday Journal", "A useful journal for a birthday.")],
    )
    index = SemanticIndex(
        catalog=catalog,
        embedder=FakeEmbedder(dimension=8),
        cache_dir=str(tmp_path / "cache"),
        query_cache_size=2,
    )

    vectors = index.get_product_embeddings()
    centroids = index.get_category_centroids()

    assert index.available
    assert index.get_product_ids() == ["p1"]
    assert vectors.shape == (1, 8)
    assert not vectors.flags.writeable
    assert np.allclose(centroids["Curated Gifts"], vectors[0])


def test_dense_recommender_threshold_filtering(tmp_path: Path) -> None:
    """Dense ranking excludes hits below the configured threshold."""
    catalog, _ = _catalog(
        tmp_path,
        [
            _payload("p1", "Birthday Gift", "A thoughtful birthday present."),
            _payload("p2", "Wedding Gift", "A lovely wedding present."),
        ],
    )
    profile = OccasionProfile(
        name="Birthday",
        matched_by="exact",
        confidence=1.0,
        matched_text="Birthday",
        description="Birthday gifts",
        keywords=["birthday"],
        category_boosts={},
    )
    index = StubSemanticIndex(
        [
            SemanticHit(product_id="p1", similarity=0.30),
            SemanticHit(product_id="p2", similarity=0.20),
        ]
    )
    recommender = DenseRecommender(
        resolver=StubResolver(profile),
        index=index,
        catalog=catalog,
        min_similarity=0.25,
    )

    results = recommender.recommend("Birthday", 5)

    assert [result.product.product_id for result in results] == ["p1"]
    assert results[0].score == 0.3
    assert results[0].reasons == ["Semantic match (0.30)"]
