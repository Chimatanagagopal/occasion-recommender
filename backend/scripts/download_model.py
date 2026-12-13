"""Download and load the configured sentence-transformer model once."""

import sys
from pathlib import Path
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings  # noqa: E402
from app.services.embeddings.embedder import SentenceTransformerEmbedder  # noqa: E402


def main() -> None:
    """Load the model, embed a probe, and print dimension and elapsed time."""
    sys.stdout.reconfigure(encoding="utf-8")
    settings = get_settings()
    embedder = SentenceTransformerEmbedder(
        settings.embedding_model,
        dimension=settings.embedding_dimension,
        batch_size=settings.embedding_batch_size,
    )
    started_at = perf_counter()
    vectors = embedder.embed(["model download probe"])
    elapsed = perf_counter() - started_at
    print(f"Model: {settings.embedding_model}")
    print(f"Dimension: {vectors.shape[1]}")
    print(f"Load and embed time: {elapsed:.2f}s")


if __name__ == "__main__":
    main()
