"""Pinecone implementation of the shared vector-store protocol."""

import logging
import time
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

from app.services.vector_store.faiss_store import VectorHit

logger = logging.getLogger(__name__)


class PineconeVectorStore:
    """Serverless Pinecone namespace synchronized with a product catalog."""

    name = "pinecone"

    def __init__(
        self,
        *,
        api_key: str,
        index_name: str,
        namespace: str,
        cloud: str,
        region: str,
        dimension: int,
        ready_timeout_seconds: float,
        catalog_hash: str,
        ids: list[str],
        vectors: np.ndarray,
        categories: Mapping[str, str],
        client: Any | None = None,
    ) -> None:
        """Create/connect to an index and synchronize its catalog namespace."""
        self._namespace = namespace
        self._index_name = index_name
        self._client = client or self._create_client(api_key)
        self._ensure_index(cloud, region, dimension, ready_timeout_seconds)
        self._index = self._client.Index(index_name)
        self._sync_catalog(catalog_hash, ids, vectors, categories)

    @staticmethod
    def _create_client(api_key: str) -> Any:
        """Construct the official Pinecone client lazily."""
        from pinecone import Pinecone

        return Pinecone(api_key=api_key)

    def _ensure_index(
        self,
        cloud: str,
        region: str,
        dimension: int,
        ready_timeout_seconds: float,
    ) -> None:
        """Create a missing serverless index and wait until it is ready."""
        from pinecone import ServerlessSpec

        existing_names = set(self._client.list_indexes().names())
        if self._index_name not in existing_names:
            self._client.create_index(
                name=self._index_name,
                dimension=dimension,
                metric="cosine",
                spec=ServerlessSpec(cloud=cloud, region=region),
            )

        deadline = time.monotonic() + ready_timeout_seconds
        while True:
            description = self._client.describe_index(self._index_name)
            status = getattr(description, "status", None)
            if isinstance(description, Mapping):
                status = description.get("status", status)
            ready = (
                status.get("ready", False)
                if isinstance(status, Mapping)
                else getattr(status, "ready", False)
            )
            if ready:
                return
            if time.monotonic() >= deadline:
                raise TimeoutError("Pinecone index readiness timed out")
            time.sleep(min(1.0, max(0.0, deadline - time.monotonic())))

    def _namespace_count(self) -> int:
        """Return the vector count for this configured namespace."""
        stats = self._index.describe_index_stats()
        namespaces = getattr(stats, "namespaces", None)
        if isinstance(stats, Mapping):
            namespaces = stats.get("namespaces", namespaces)
        namespace_stats = (namespaces or {}).get(self._namespace)
        if namespace_stats is None:
            return 0
        if isinstance(namespace_stats, Mapping):
            return int(namespace_stats.get("vector_count", 0))
        return int(getattr(namespace_stats, "vector_count", 0))

    def _stored_catalog_hash(self, sample_id: str) -> str | None:
        """Read a stored catalog hash from a representative vector."""
        fetched = self._index.fetch(ids=[sample_id], namespace=self._namespace)
        vectors = getattr(fetched, "vectors", None)
        if isinstance(fetched, Mapping):
            vectors = fetched.get("vectors", vectors)
        record = (vectors or {}).get(sample_id)
        if record is None:
            return None
        metadata = getattr(record, "metadata", None)
        if isinstance(record, Mapping):
            metadata = record.get("metadata", metadata)
        if isinstance(metadata, Mapping):
            stored_hash = metadata.get("hash")
            return stored_hash if isinstance(stored_hash, str) else None
        return None

    def _sync_catalog(
        self,
        catalog_hash: str,
        ids: list[str],
        vectors: np.ndarray,
        categories: Mapping[str, str],
    ) -> None:
        """Upsert catalog vectors only when count or stored hash has changed."""
        count = self._namespace_count()
        stored_hash = self._stored_catalog_hash(ids[0]) if ids and count else None
        if count == len(ids) and (not ids or stored_hash == catalog_hash):
            logger.info("pinecone index up to date")
            return

        matrix = np.asarray(vectors, dtype=np.float32)
        for start in range(0, len(ids), 100):
            batch = [
                {
                    "id": identifier,
                    "values": matrix[index].tolist(),
                    "metadata": {
                        "product_id": identifier,
                        "category": categories.get(identifier, "General"),
                        "hash": catalog_hash,
                    },
                }
                for index, identifier in enumerate(
                    ids[start : start + 100],
                    start=start,
                )
            ]
            if batch:
                self._index.upsert(vectors=batch, namespace=self._namespace)

    def upsert(
        self,
        ids: list[str],
        vectors: np.ndarray,
        metadata: Mapping[str, Any] | Sequence[Any] | None = None,
    ) -> None:
        """Upsert vectors and optional metadata into the configured namespace."""
        matrix = np.asarray(vectors, dtype=np.float32)
        batch: list[dict[str, Any]] = []
        for index, identifier in enumerate(ids):
            if isinstance(metadata, Mapping):
                item_metadata = metadata.get(identifier, {})
            elif metadata is not None and index < len(metadata):
                item_metadata = metadata[index]
            else:
                item_metadata = {}
            batch.append(
                {
                    "id": identifier,
                    "values": matrix[index].tolist(),
                    "metadata": dict(item_metadata or {}),
                }
            )
        for start in range(0, len(batch), 100):
            if batch[start : start + 100]:
                self._index.upsert(
                    vectors=batch[start : start + 100],
                    namespace=self._namespace,
                )

    def query(self, vector: np.ndarray, top_k: int) -> list[VectorHit]:
        """Query the configured namespace with a normalized cosine vector."""
        if top_k <= 0:
            return []
        query_vector = np.asarray(vector, dtype=np.float32).reshape(-1).tolist()
        response = self._index.query(
            vector=query_vector,
            top_k=top_k,
            namespace=self._namespace,
            include_metadata=False,
        )
        matches = getattr(response, "matches", None)
        if isinstance(response, Mapping):
            matches = response.get("matches", matches)
        hits: list[VectorHit] = []
        for match in matches or []:
            identifier = getattr(match, "id", None)
            score = getattr(match, "score", None)
            if isinstance(match, Mapping):
                identifier = match.get("id", identifier)
                score = match.get("score", score)
            if identifier is not None and score is not None:
                hits.append(VectorHit(id=str(identifier), score=float(score)))
        return hits

    def count(self) -> int:
        """Return the indexed vector count for the configured namespace."""
        return self._namespace_count()
