"""Disk and query caches for product and query embeddings."""

import hashlib
import json
import logging
import os
from collections import OrderedDict
from pathlib import Path
from time import perf_counter

import numpy as np

from app.services.catalog import Catalog
from app.services.embeddings.embedder import Embedder
from app.services.embeddings.product_text import build_embedding_text

logger = logging.getLogger(__name__)


class QueryEmbeddingCache:
    """Least-recently-used cache for one-text query embeddings."""

    def __init__(self, embedder: Embedder, max_size: int) -> None:
        """Create a cache around an embedder."""
        self._embedder = embedder
        self._max_size = max_size
        self._vectors: OrderedDict[str, np.ndarray] = OrderedDict()

    def embed(self, text: str) -> np.ndarray:
        """Return a cached or newly computed query vector."""
        cached = self._vectors.pop(text, None)
        if cached is not None:
            self._vectors[text] = cached
            return cached.copy()

        vector = self._embedder.embed([text])[0]
        self._vectors[text] = vector.copy()
        if len(self._vectors) > self._max_size:
            self._vectors.popitem(last=False)
        return vector.copy()


class EmbeddingCache:
    """Load or compute product embeddings with a catalog/model hash."""

    def __init__(self, cache_dir: str | Path) -> None:
        """Create a cache rooted at the supplied directory."""
        self._cache_dir = Path(cache_dir)

    def catalog_hash(self, model_name: str, catalog: Catalog) -> str:
        """Hash the model and every product identifier/text pair."""
        products = [
            (str(product.product_id), build_embedding_text(product))
            for product in catalog.get_all()
        ]
        payload = json.dumps(
            {"model": model_name, "products": products},
            ensure_ascii=False,
            separators=(",", ":"),
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def _paths(self, key: str) -> tuple[Path, Path]:
        """Return matrix and identifier paths for a cache key."""
        return (
            self._cache_dir / f"{key}.npy",
            self._cache_dir / f"{key}.ids.json",
        )

    def _load(
        self,
        matrix_path: Path,
        ids_path: Path,
        expected_ids: list[str],
        dimension: int,
    ) -> np.ndarray:
        """Load and validate a cached matrix and identifier list."""
        with ids_path.open(encoding="utf-8") as ids_file:
            ids = json.load(ids_file)
        if ids != expected_ids:
            raise ValueError("Cached product identifiers do not match")

        vectors = np.load(matrix_path, allow_pickle=False)
        vectors = np.asarray(vectors, dtype=np.float32)
        if vectors.shape != (len(expected_ids), dimension):
            raise ValueError(
                f"Cached matrix shape {vectors.shape} does not match "
                f"{(len(expected_ids), dimension)}"
            )
        if not np.all(np.isfinite(vectors)):
            raise ValueError("Cached matrix contains non-finite values")
        return vectors

    def _save(
        self,
        matrix_path: Path,
        ids_path: Path,
        vectors: np.ndarray,
        ids: list[str],
    ) -> None:
        """Atomically save a matrix and identifier list."""
        self._cache_dir.mkdir(parents=True, exist_ok=True)
        matrix_tmp = matrix_path.with_suffix(".npy.tmp")
        ids_tmp = ids_path.with_suffix(".ids.json.tmp")
        with matrix_tmp.open("wb") as matrix_file:
            np.save(matrix_file, vectors)
        with ids_tmp.open("w", encoding="utf-8") as ids_file:
            json.dump(ids, ids_file, ensure_ascii=False)
        os.replace(matrix_tmp, matrix_path)
        os.replace(ids_tmp, ids_path)

    def load_or_compute(
        self,
        catalog: Catalog,
        embedder: Embedder,
        model_name: str,
    ) -> tuple[np.ndarray, list[str], str]:
        """Reuse a valid cache or compute and persist embeddings."""
        products = catalog.get_all()
        ids = [str(product.product_id) for product in products]
        texts = [build_embedding_text(product) for product in products]
        key = self.catalog_hash(model_name, catalog)
        matrix_path, ids_path = self._paths(key)

        try:
            vectors = self._load(
                matrix_path,
                ids_path,
                ids,
                embedder.dimension,
            )
        except (OSError, ValueError, json.JSONDecodeError):
            if matrix_path.exists() or ids_path.exists():
                logger.warning(
                    "Embedding cache is corrupt; recomputing products"
                )
        else:
            logger.info("embeddings loaded from cache")
            return vectors, ids, "cache"

        started_at = perf_counter()
        vectors = embedder.embed(texts)
        vectors = np.asarray(vectors, dtype=np.float32)
        if vectors.shape != (len(ids), embedder.dimension):
            raise ValueError(
                f"Embedder returned shape {vectors.shape}, expected "
                f"{(len(ids), embedder.dimension)}"
            )
        try:
            self._save(matrix_path, ids_path, vectors, ids)
        except OSError as error:
            logger.warning("Could not save embedding cache: %s", error)
        logger.info(
            "embeddings computed (%d products in %.2fs)",
            len(ids),
            perf_counter() - started_at,
        )
        return vectors, ids, "computed"
