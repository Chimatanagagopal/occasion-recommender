"""Offline tests for Pinecone vector storage and FAISS fallbacks."""

import json
import logging
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest

from app.core.config import Settings
from app.services.catalog import Catalog
from app.services.embeddings.embedder import FakeEmbedder
from app.services.search.semantic_index import SemanticIndex
from app.services.vector_store.pinecone_store import PineconeVectorStore


class FakeIndex:
    """Fake Pinecone index recording calls and stored data."""

    def __init__(self, vector_count: int = 0, stored_hash: str | None = None) -> None:
        self.vectors: dict[str, dict[str, Any]] = {}
        self.vector_count = vector_count
        self.stored_hash = stored_hash
        self.upserts: list[dict[str, Any]] = []
        self.query_error: Exception | None = None

    def describe_index_stats(self) -> dict[str, Any]:
        """Return fake namespace statistics."""
        return {
            "namespaces": {
                "products": {"vector_count": self.vector_count},
            }
        }

    def fetch(self, ids: list[str], namespace: str) -> dict[str, Any]:
        """Return stored metadata for the representative vector."""
        return {
            "vectors": {
                ids[0]: {"metadata": {"hash": self.stored_hash}}
            }
        }

    def upsert(self, vectors: list[dict[str, Any]], namespace: str) -> None:
        """Record fake vectors and update its namespace count."""
        self.upserts.extend(vectors)
        self.vector_count = len(vectors)
        if vectors:
            self.stored_hash = vectors[0]["metadata"]["hash"]

    def query(self, **kwargs: Any) -> dict[str, Any]:
        """Return fake hits or raise a configured query exception."""
        if self.query_error is not None:
            raise self.query_error
        return {"matches": []}


class FakeClient:
    """Fake Pinecone control-plane client."""

    def __init__(
        self,
        index: FakeIndex | None = None,
        existing: bool = False,
        create_error: Exception | None = None,
    ) -> None:
        self.index = index or FakeIndex()
        self.existing = existing
        self.create_error = create_error
        self.created: list[dict[str, Any]] = []

    def list_indexes(self) -> Any:
        """Return fake index names in the SDK response shape."""
        return SimpleNamespace(
            names=lambda: ["occasion-products"] if self.existing else []
        )

    def create_index(self, **kwargs: Any) -> None:
        """Record index creation or raise the configured error."""
        if self.create_error is not None:
            raise self.create_error
        self.created.append(kwargs)
        self.existing = True

    def describe_index(self, name: str) -> Any:
        """Return an immediately ready fake index."""
        return SimpleNamespace(status=SimpleNamespace(ready=True))

    def Index(self, name: str) -> FakeIndex:
        """Return the fake data-plane index."""
        return self.index


def _fixtures(tmp_path: Path) -> tuple[Catalog, Settings]:
    """Write a small valid product catalog and return settings."""
    products = [
        {
            "id": "p1",
            "categoryId": "cat",
            "name": "Birthday Gift",
            "description": "A thoughtful birthday gift for a friend.",
            "price": 25,
            "status": "ACTIVE",
            "isApproved": True,
        },
        {
            "id": "p2",
            "categoryId": "cat",
            "name": "Wedding Gift",
            "description": "A thoughtful wedding gift for a couple.",
            "price": 25,
            "status": "ACTIVE",
            "isApproved": True,
        },
    ]
    catalog_path = tmp_path / "products.json"
    labels_path = tmp_path / "labels.json"
    catalog_path.write_text(json.dumps(products), encoding="utf-8")
    labels_path.write_text(json.dumps({"cat": "Curated Gifts"}), encoding="utf-8")
    settings = Settings(
        _env_file=None,
        catalog_path=str(catalog_path),
        category_labels_path=str(labels_path),
        embedding_model="fake",
        embedding_dimension=8,
        embedding_cache_dir=str(tmp_path / "cache"),
    )
    return Catalog(settings), settings


def _pinecone_store(
    catalog: Catalog,
    settings: Settings,
    client: FakeClient,
) -> PineconeVectorStore:
    """Create a Pinecone store with fake catalog vectors and client."""
    ids = [str(product.product_id) for product in catalog.get_all()]
    vectors = np.eye(len(ids), 8, dtype=np.float32)
    categories = {
        str(product.product_id): product.vendor_category_desc or "General"
        for product in catalog.get_all()
    }
    return PineconeVectorStore(
        api_key="test-key-never-log",
        index_name=settings.pinecone_index,
        namespace=settings.pinecone_namespace,
        cloud=settings.pinecone_cloud,
        region=settings.pinecone_region,
        dimension=8,
        ready_timeout_seconds=1,
        catalog_hash="catalog-hash",
        ids=ids,
        vectors=vectors,
        categories=categories,
        client=client,
    )


def test_pinecone_creates_missing_index_and_upserts(tmp_path: Path) -> None:
    """Missing index is created and all catalog products are synchronized."""
    catalog, settings = _fixtures(tmp_path)
    client = FakeClient()

    _pinecone_store(catalog, settings, client)

    assert client.created[0]["dimension"] == 8
    assert client.created[0]["metric"] == "cosine"
    assert len(client.index.upserts) == 2
    assert client.index.upserts[0]["metadata"] == {
        "product_id": "p1",
        "category": "Curated Gifts",
        "hash": "catalog-hash",
    }


def test_pinecone_upserts_when_count_or_hash_differs(tmp_path: Path) -> None:
    """A vector-count mismatch triggers a full catalog upsert."""
    catalog, settings = _fixtures(tmp_path)
    client = FakeClient(index=FakeIndex(vector_count=1), existing=True)

    _pinecone_store(catalog, settings, client)

    assert len(client.index.upserts) == 2


def test_pinecone_skips_upsert_when_catalog_hash_matches(tmp_path: Path) -> None:
    """Matching namespace count and stored hash avoid redundant upserts."""
    catalog, settings = _fixtures(tmp_path)
    client = FakeClient(
        index=FakeIndex(vector_count=2, stored_hash="catalog-hash"),
        existing=True,
    )

    _pinecone_store(catalog, settings, client)

    assert client.index.upserts == []


def test_semantic_index_falls_back_to_faiss_on_startup_error(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A Pinecone startup error falls back safely without logging the key."""
    catalog, settings = _fixtures(tmp_path)
    secret = "test-key-never-log"
    error_client = FakeClient(create_error=RuntimeError(f"auth failed {secret}"))

    with caplog.at_level(logging.WARNING):
        index = SemanticIndex(
            catalog=catalog,
            embedder=FakeEmbedder(dimension=8),
            cache_dir=settings.embedding_cache_dir,
            query_cache_size=4,
            vector_backend="pinecone",
            pinecone_api_key=secret,
            pinecone_client=error_client,
            pinecone_ready_timeout_seconds=1,
        )

    assert index.available is True
    assert index.vector_backend == "faiss"
    assert index.vector_fallback_reason == (
        "Pinecone initialization failed (RuntimeError)"
    )
    assert secret not in caplog.text


def test_semantic_index_falls_back_to_faiss_on_query_error(
    tmp_path: Path,
) -> None:
    """A Pinecone query error switches the request to the FAISS index."""
    catalog, settings = _fixtures(tmp_path)
    fake_index = FakeIndex()
    client = FakeClient(index=fake_index)
    index = SemanticIndex(
        catalog=catalog,
        embedder=FakeEmbedder(dimension=8),
        cache_dir=settings.embedding_cache_dir,
        query_cache_size=4,
        vector_backend="pinecone",
        pinecone_api_key="test-key-never-log",
        pinecone_client=client,
        pinecone_ready_timeout_seconds=1,
    )
    fake_index.query_error = RuntimeError("secret must not be surfaced")

    hits = index.search("birthday gift", 2)

    assert index.vector_backend == "faiss"
    assert index.vector_fallback_reason == "Pinecone query failed (RuntimeError)"
    assert len(hits) == 2


def test_missing_pinecone_key_falls_back_without_client(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A missing key selects FAISS and reports only key absence."""
    catalog, settings = _fixtures(tmp_path)

    with caplog.at_level(logging.INFO):
        index = SemanticIndex(
            catalog=catalog,
            embedder=FakeEmbedder(dimension=8),
            cache_dir=settings.embedding_cache_dir,
            query_cache_size=4,
            vector_backend="pinecone",
            pinecone_api_key="",
        )

    assert index.available is True
    assert index.vector_backend == "faiss"
    assert index.vector_fallback_reason == "Pinecone API key is not configured"
    assert index.pinecone_key_configured is False
    assert "Pinecone key configured: false" in caplog.text
