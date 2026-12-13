"""Precompute product embeddings through the application's semantic-index path."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.search.semantic_index import get_semantic_index  # noqa: E402


def main() -> None:
    """Build and persist the configured catalog embedding cache."""
    semantic_index = get_semantic_index()
    if not semantic_index.available:
        raise RuntimeError(
            "Could not warm the product embedding cache: "
            f"{semantic_index.unavailable_reason}"
        )

    print(
        "Cached embeddings for "
        f"{len(semantic_index.get_product_ids())} products "
        f"({semantic_index.embeddings_source})"
    )


if __name__ == "__main__":
    main()
