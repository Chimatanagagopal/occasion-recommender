"""Sentence-transformer and deterministic test embedder implementations."""

import hashlib
from typing import Protocol

import numpy as np


class Embedder(Protocol):
    """Embed text into L2-normalised float32 vectors."""

    name: str
    dimension: int

    def embed(self, texts: list[str]) -> np.ndarray:
        """Return a matrix with shape (n, dimension)."""
        ...


class FakeEmbedder:
    """Deterministic hash-based embedder for offline tests."""

    name = "fake"

    def __init__(self, dimension: int = 384) -> None:
        """Create a deterministic embedder with the requested dimension."""
        self.dimension = dimension

    def embed(self, texts: list[str]) -> np.ndarray:
        """Return deterministic, normalised vectors for the supplied texts."""
        vectors = np.zeros((len(texts), self.dimension), dtype=np.float32)
        for row, text in enumerate(texts):
            digest = hashlib.sha256(text.encode("utf-8")).digest()
            repeated = np.resize(
                np.frombuffer(digest, dtype=np.uint8),
                self.dimension,
            )
            vector = repeated.astype(np.float32) - 127.5
            norm = float(np.linalg.norm(vector))
            if norm > 0.0:
                vector /= norm
            vectors[row] = vector
        return vectors


class SentenceTransformerEmbedder:
    """Lazy CPU sentence-transformer embedder."""

    def __init__(
        self,
        model_name: str,
        dimension: int = 384,
        batch_size: int = 32,
    ) -> None:
        """Configure a model without importing or loading it."""
        self.name = model_name
        self.dimension = dimension
        self._batch_size = batch_size
        self._model = None

    def _load_model(self):
        """Import and load the configured model on CPU."""
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(
                self.name,
                device="cpu",
            )
        return self._model

    def embed(self, texts: list[str]) -> np.ndarray:
        """Return normalised float32 vectors for the supplied texts."""
        model = self._load_model()
        if not texts:
            return np.empty((0, self.dimension), dtype=np.float32)

        encoded = model.encode(
            texts,
            batch_size=self._batch_size,
            show_progress_bar=False,
            convert_to_numpy=True,
            normalize_embeddings=True,
        )
        vectors = np.asarray(encoded, dtype=np.float32)
        if vectors.ndim != 2 or vectors.shape != (len(texts), self.dimension):
            raise ValueError(
                "Embedding model returned shape "
                f"{vectors.shape}, expected {(len(texts), self.dimension)}"
            )
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        np.divide(vectors, norms, out=vectors, where=norms > 0.0)
        return vectors
