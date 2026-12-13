"""In-memory Faiss vector store."""

from collections.abc import Mapping, Sequence
from typing import Any, Protocol

import faiss
import numpy as np
from pydantic import BaseModel


class VectorHit(BaseModel):
    """A vector-store result with a cosine similarity score."""

    id: str
    score: float


class VectorStore(Protocol):
    """Store and query normalised vectors."""

    name: str

    def upsert(
        self,
        ids: list[str],
        vectors: np.ndarray,
        metadata: Mapping[str, Any] | Sequence[Any] | None = None,
    ) -> None:
        """Insert or replace vectors and optional metadata."""
        ...

    def query(self, vector: np.ndarray, top_k: int) -> list[VectorHit]:
        """Return nearest vectors ordered by descending similarity."""
        ...

    def count(self) -> int:
        """Return the number of indexed vectors."""
        ...


class FaissVectorStore:
    """Faiss inner-product index over normalised vectors."""

    name = "faiss"

    def __init__(self, dimension: int) -> None:
        """Create an empty index with the supplied vector dimension."""
        self._dimension = dimension
        self._vectors_by_id: dict[str, np.ndarray] = {}
        self._metadata_by_id: dict[str, Any] = {}
        self._ids: list[str] = []
        self._index: faiss.IndexFlatIP | None = None

    def upsert(
        self,
        ids: list[str],
        vectors: np.ndarray,
        metadata: Mapping[str, Any] | Sequence[Any] | None = None,
    ) -> None:
        """Insert or replace vectors and optional metadata."""
        matrix = np.asarray(vectors, dtype=np.float32)
        if matrix.ndim != 2 or matrix.shape != (len(ids), self._dimension):
            raise ValueError(
                f"Vectors shape {matrix.shape} does not match "
                f"{(len(ids), self._dimension)}"
            )
        if len(set(ids)) != len(ids):
            raise ValueError("Vector-store ids must be unique")

        metadata_by_id: dict[str, Any] = {}
        if isinstance(metadata, Mapping):
            metadata_by_id = {
                str(identifier): metadata.get(str(identifier))
                for identifier in ids
            }
        elif metadata is not None:
            metadata_by_id = {
                identifier: value
                for identifier, value in zip(ids, metadata)
            }

        faiss.normalize_L2(matrix)
        for identifier, vector in zip(ids, matrix):
            self._vectors_by_id[identifier] = vector.copy()
            self._metadata_by_id[identifier] = metadata_by_id.get(identifier)

        self._ids = list(self._vectors_by_id)
        self._rebuild()

    def _rebuild(self) -> None:
        """Rebuild the Faiss index from the current vector mapping."""
        if not self._ids:
            self._index = None
            return
        matrix = np.vstack([self._vectors_by_id[identifier] for identifier in self._ids])
        index = faiss.IndexFlatIP(self._dimension)
        index.add(matrix)
        self._index = index

    def query(self, vector: np.ndarray, top_k: int) -> list[VectorHit]:
        """Return nearest vectors ordered by descending similarity."""
        if self._index is None or top_k <= 0:
            return []
        query_vector = np.asarray(vector, dtype=np.float32)
        if query_vector.ndim == 1:
            query_vector = query_vector.reshape(1, -1)
        if query_vector.shape != (1, self._dimension):
            raise ValueError(
                f"Query shape {query_vector.shape} does not match "
                f"(1, {self._dimension})"
            )
        faiss.normalize_L2(query_vector)
        scores, indices = self._index.search(
            query_vector,
            min(top_k, len(self._ids)),
        )
        return [
            VectorHit(id=self._ids[index], score=float(score))
            for score, index in zip(scores[0], indices[0])
            if index >= 0
        ]

    def count(self) -> int:
        """Return the number of indexed vectors."""
        return len(self._ids)
