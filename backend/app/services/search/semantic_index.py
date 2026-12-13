"""Semantic product index built from cached embeddings."""

import logging
from functools import lru_cache
from typing import Protocol

from pydantic import BaseModel

from app.core.config import get_settings
from app.services.catalog import Catalog, get_catalog
from app.services.embeddings.cache import EmbeddingCache, QueryEmbeddingCache
from app.services.embeddings.embedder import (
    Embedder,
    SentenceTransformerEmbedder,
)
from app.services.vector_store.faiss_store import FaissVectorStore

logger = logging.getLogger(__name__)


class SemanticHit(BaseModel):
    """A product identifier and cosine similarity."""

    product_id: str
    similarity: float


class SemanticIndexProtocol(Protocol):
    """Semantic search interface used by dense recommendation."""

    available: bool
    unavailable_reason: str | None

    def search(self, text: str, top_k: int) -> list[SemanticHit]:
        """Search by text and return similarity hits."""
        ...


class SemanticIndex:
    """Build and query a Faiss index from catalog embeddings."""

    def __init__(
        self,
        catalog: Catalog,
        embedder: Embedder,
        cache_dir: str,
        query_cache_size: int,
        vector_backend: str = "faiss",
    ) -> None:
        """Build the index, degrading to unavailable on failure."""
        self.available = False
        self.unavailable_reason: str | None = None
        self.embeddings_source = "computed"
        self.vector_backend = "faiss"
        self._query_cache: QueryEmbeddingCache | None = None
        self._store: FaissVectorStore | None = None

        try:
            if vector_backend != "faiss":
                logger.warning(
                    "Unsupported vector backend %s; using faiss",
                    vector_backend,
                )
            cache = EmbeddingCache(cache_dir)
            vectors, ids, source = cache.load_or_compute(
                catalog,
                embedder,
                embedder.name,
            )
            embedder.embed([])
            store = FaissVectorStore(embedder.dimension)
            store.upsert(ids, vectors)
            self._store = store
            self._query_cache = QueryEmbeddingCache(
                embedder,
                query_cache_size,
            )
            self.embeddings_source = source
            self.available = True
        except Exception as error:
            self.unavailable_reason = f"{type(error).__name__}: {error}"
            logger.warning(
                "Semantic index unavailable; using BM25 fallback: %s",
                self.unavailable_reason,
            )

    def search(self, text: str, top_k: int) -> list[SemanticHit]:
        """Search with a cached query embedding."""
        if not self.available or self._query_cache is None or self._store is None:
            return []
        vector = self._query_cache.embed(text)
        return [
            SemanticHit(product_id=hit.id, similarity=hit.score)
            for hit in self._store.query(vector, top_k)
        ]


@lru_cache(maxsize=1)
def get_semantic_index() -> SemanticIndex:
    """Return the process-cached semantic index."""
    settings = get_settings()
    embedder = SentenceTransformerEmbedder(
        settings.embedding_model,
        dimension=settings.embedding_dimension,
        batch_size=settings.embedding_batch_size,
    )
    return SemanticIndex(
        catalog=get_catalog(),
        embedder=embedder,
        cache_dir=settings.embedding_cache_dir,
        query_cache_size=settings.embedding_cache_size,
        vector_backend=settings.vector_backend,
    )
