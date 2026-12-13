"""Semantic product index built from cached embeddings."""

import logging
from functools import lru_cache
from typing import Protocol

import numpy as np
from pydantic import BaseModel

from app.core.config import get_settings
from app.services.catalog import Catalog, get_catalog
from app.services.embeddings.cache import EmbeddingCache, QueryEmbeddingCache
from app.services.embeddings.embedder import (
    Embedder,
    SentenceTransformerEmbedder,
)
from app.services.vector_store.faiss_store import FaissVectorStore
from app.services.vector_store.pinecone_store import PineconeVectorStore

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

    def embed_query(self, text: str) -> np.ndarray:
        """Return the shared cached embedding for a query."""
        ...

    def get_product_embeddings(self) -> np.ndarray:
        """Return the product embedding matrix in product-id order."""
        ...

    def get_product_ids(self) -> list[str]:
        """Return product ids aligned with the embedding matrix."""
        ...

    def get_category_centroids(self) -> dict[str, np.ndarray]:
        """Return normalized category-centroid embeddings."""
        ...


class SemanticIndex:
    """Build and query the configured semantic vector index."""

    def __init__(
        self,
        catalog: Catalog,
        embedder: Embedder,
        cache_dir: str,
        query_cache_size: int,
        vector_backend: str = "faiss",
        pinecone_api_key: str = "",
        pinecone_index: str = "occasion-products",
        pinecone_namespace: str = "products",
        pinecone_cloud: str = "aws",
        pinecone_region: str = "us-east-1",
        pinecone_ready_timeout_seconds: float = 120.0,
        pinecone_client=None,
    ) -> None:
        """Build the index, degrading to unavailable on failure."""
        self.available = False
        self.unavailable_reason: str | None = None
        self.embeddings_source = "computed"
        self.vector_backend = "faiss"
        self.vector_backend_requested = vector_backend
        self.vector_fallback_reason: str | None = None
        self.pinecone_key_configured = bool(pinecone_api_key)
        self._query_cache: QueryEmbeddingCache | None = None
        self._store = None
        self._faiss_store: FaissVectorStore | None = None
        self.embedder = embedder
        self._product_embeddings = np.empty(
            (0, embedder.dimension),
            dtype=np.float32,
        )
        self._product_embeddings.setflags(write=False)
        self._product_ids: list[str] = []
        self._category_centroids: dict[str, np.ndarray] = {}

        try:
            if vector_backend not in {"faiss", "pinecone"}:
                logger.warning("Unsupported vector backend; using faiss")
                self.vector_fallback_reason = "Unsupported vector backend"
            cache = EmbeddingCache(cache_dir)
            vectors, ids, source = cache.load_or_compute(
                catalog,
                embedder,
                embedder.name,
            )
            vectors = self._normalize_rows(vectors)
            self._product_ids = list(ids)
            self._product_embeddings = vectors
            self._product_embeddings.setflags(write=False)
            self._category_centroids = self._build_category_centroids(
                catalog,
                ids,
                vectors,
            )
            catalog_hash = cache.catalog_hash(embedder.name, catalog)
            embedder.embed([])
            faiss_store = FaissVectorStore(embedder.dimension)
            categories = {
                str(product.product_id): product.vendor_category_desc or "General"
                for product in catalog.get_all()
            }
            faiss_store.upsert(
                ids,
                vectors,
                metadata={
                    identifier: {
                        "product_id": identifier,
                        "category": categories[identifier],
                    }
                    for identifier in ids
                },
            )
            self._faiss_store = faiss_store
            store = faiss_store

            if vector_backend == "pinecone":
                logger.info(
                    "Pinecone key configured: %s",
                    str(bool(pinecone_api_key)).lower(),
                )
                if not pinecone_api_key:
                    self.vector_fallback_reason = (
                        "Pinecone API key is not configured"
                    )
                    logger.warning(
                        "Pinecone requested without an API key; using FAISS"
                    )
                else:
                    try:
                        store = PineconeVectorStore(
                            api_key=pinecone_api_key,
                            index_name=pinecone_index,
                            namespace=pinecone_namespace,
                            cloud=pinecone_cloud,
                            region=pinecone_region,
                            dimension=embedder.dimension,
                            ready_timeout_seconds=pinecone_ready_timeout_seconds,
                            catalog_hash=catalog_hash,
                            ids=ids,
                            vectors=vectors,
                            categories=categories,
                            client=pinecone_client,
                        )
                    except Exception as error:
                        reason = (
                            "Pinecone initialization failed "
                            f"({type(error).__name__})"
                        )
                        self.vector_fallback_reason = reason
                        logger.warning("%s; using FAISS", reason)
                    else:
                        self.vector_backend = "pinecone"

            self._store = store
            self._query_cache = QueryEmbeddingCache(
                embedder,
                query_cache_size,
            )
            self.embeddings_source = source
            self.available = True
        except Exception as error:
            self.unavailable_reason = f"{type(error).__name__}: {error}"
            if vector_backend == "pinecone":
                self.vector_fallback_reason = (
                    "Semantic index initialization failed "
                    f"({type(error).__name__})"
                )
            logger.warning(
                "Semantic index unavailable; using BM25 fallback: %s",
                self.unavailable_reason,
            )

    @property
    def vector_backend_requested(self) -> str:
        """Return the configured vector backend."""
        return self._vector_backend_requested

    @vector_backend_requested.setter
    def vector_backend_requested(self, value: str) -> None:
        self._vector_backend_requested = value

    @property
    def vector_fallback_reason(self) -> str | None:
        """Return a sanitized reason when FAISS replaced a requested backend."""
        return self._vector_fallback_reason

    @vector_fallback_reason.setter
    def vector_fallback_reason(self, value: str | None) -> None:
        self._vector_fallback_reason = value

    @property
    def pinecone_key_configured(self) -> bool:
        """Return only whether a Pinecone API key was configured."""
        return self._pinecone_key_configured

    @pinecone_key_configured.setter
    def pinecone_key_configured(self, value: bool) -> None:
        self._pinecone_key_configured = value

    @staticmethod
    def _normalize_rows(vectors: np.ndarray) -> np.ndarray:
        """Return a float32 matrix with each nonzero row L2-normalized."""
        matrix = np.asarray(vectors, dtype=np.float32).copy()
        norms = np.linalg.norm(matrix, axis=1, keepdims=True)
        np.divide(matrix, norms, out=matrix, where=norms > 0.0)
        return matrix

    @classmethod
    def _build_category_centroids(
        cls,
        catalog: Catalog,
        ids: list[str],
        vectors: np.ndarray,
    ) -> dict[str, np.ndarray]:
        """Average and normalize product vectors for each category label."""
        products_by_id = {
            str(product.product_id): product
            for product in catalog.get_all()
        }
        category_rows: dict[str, list[np.ndarray]] = {}
        for identifier, vector in zip(ids, vectors):
            product = products_by_id.get(identifier)
            if product is None:
                continue
            category = product.vendor_category_desc or "General"
            category_rows.setdefault(category, []).append(vector)

        centroids: dict[str, np.ndarray] = {}
        for category, rows in category_rows.items():
            centroid = cls._normalize_rows(np.mean(rows, axis=0, keepdims=True))[0]
            centroid.setflags(write=False)
            centroids[category] = centroid
        return centroids

    def get_product_embeddings(self) -> np.ndarray:
        """Return the read-only cached matrix aligned with product ids."""
        return self._product_embeddings

    def get_product_ids(self) -> list[str]:
        """Return product ids in the same order as the cached matrix."""
        return list(self._product_ids)

    def get_category_centroids(self) -> dict[str, np.ndarray]:
        """Return the category vectors computed from the cached product matrix."""
        return dict(self._category_centroids)

    def embed_query(self, text: str) -> np.ndarray:
        """Return a normalized query vector through the shared query cache."""
        if not self.available or self._query_cache is None:
            raise RuntimeError("Semantic index is unavailable")
        return self._query_cache.embed(text)

    def search(self, text: str, top_k: int) -> list[SemanticHit]:
        """Search with a cached query embedding and FAISS request fallback."""
        if not self.available or self._query_cache is None or self._store is None:
            return []
        vector = self.embed_query(text)
        try:
            hits = self._store.query(vector, top_k)
        except Exception as error:
            if self.vector_backend != "pinecone" or self._faiss_store is None:
                raise
            self.vector_backend = "faiss"
            self.vector_fallback_reason = (
                f"Pinecone query failed ({type(error).__name__})"
            )
            logger.warning(
                "%s; using FAISS for this and subsequent queries",
                self.vector_fallback_reason,
            )
            self._store = self._faiss_store
            hits = self._store.query(vector, top_k)
        return [
            SemanticHit(product_id=hit.id, similarity=hit.score)
            for hit in hits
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
        pinecone_api_key=settings.pinecone_api_key,
        pinecone_index=settings.pinecone_index,
        pinecone_namespace=settings.pinecone_namespace,
        pinecone_cloud=settings.pinecone_cloud,
        pinecone_region=settings.pinecone_region,
        pinecone_ready_timeout_seconds=settings.pinecone_ready_timeout_seconds,
    )
