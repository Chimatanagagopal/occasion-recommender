"""Compare placeholder, BM25, and dense results for representative occasions."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings  # noqa: E402
from app.services.catalog import get_catalog  # noqa: E402
from app.services.occasion_resolver import get_occasion_resolver  # noqa: E402
from app.services.recommender.dense import (
    DenseRecommender,
    build_dense_query,
)  # noqa: E402
from app.services.recommender.lexical import LexicalRecommender  # noqa: E402
from app.services.recommender.placeholder import PlaceholderRecommender  # noqa: E402
from app.services.search.lexical_index import get_lexical_index  # noqa: E402
from app.services.search.semantic_index import get_semantic_index  # noqa: E402

QUERIES = (
    "Birthday",
    "Wedding",
    "Diwali",
    "Valentine's Day",
    "Raksha Bandhan",
    "Housewarming",
    "baby naming ceremony",
    "xyzzy",
)
RESOLUTION_QUERIES = (
    "baby naming ceremony",
    "retirement party",
    "farewell to my boss",
    "anniversary dinner",
    "xyzzy",
    "asdf",
    "Rakhi",
    "birthdy",
)


def _print_results(label: str, results: list) -> None:
    """Print one recommender's top five product titles and scores."""
    print(f"\n{label}")
    if not results:
        print("(no results)")
        return
    for index, result in enumerate(results[:5], start=1):
        product = result.product
        category = product.vendor_category_desc or "General"
        print(
            f"{index}. {product.title} [{category}] "
            f"(score={result.score:.4f})"
        )


def _print_dense_similarities(
    query: str,
    profile,
    semantic_index,
) -> None:
    """Print the top three raw dense similarities, including below threshold."""
    if not semantic_index.available:
        print("(dense unavailable)")
        return
    hits = semantic_index.search(build_dense_query(profile, query), 3)
    for index, hit in enumerate(hits, start=1):
        product = get_catalog().get_by_id(hit.product_id)
        title = product.title if product is not None else hit.product_id
        print(f"{index}. {title} (similarity={hit.similarity:.4f})")


def main() -> None:
    """Compare placeholder, BM25, and dense output for each query."""
    sys.stdout.reconfigure(encoding="utf-8")
    catalog = get_catalog()
    settings = get_settings()
    resolver = get_occasion_resolver()
    placeholder = PlaceholderRecommender(catalog)
    lexical = LexicalRecommender(
        resolver=resolver,
        index=get_lexical_index(),
        catalog=catalog,
    )
    semantic_index = get_semantic_index()
    dense = DenseRecommender(
        resolver=resolver,
        index=semantic_index,
        catalog=catalog,
        min_similarity=settings.dense_min_similarity,
    )

    for query in QUERIES:
        print(f"\n=== {query} ===")
        _print_results("Placeholder", placeholder.recommend(query, 5))
        _print_results("BM25", lexical.recommend(query, 5))
        _print_results("Dense", dense.recommend(query, 5))
        if query in {"baby naming ceremony", "xyzzy"}:
            print("Dense raw similarities (top 3)")
            profile = resolver.resolve(query)
            _print_dense_similarities(query, profile, semantic_index)

    print("\n=== Occasion resolution ===")
    for query in RESOLUTION_QUERIES:
        profile = resolver.resolve(query)
        alternatives = ", ".join(profile.alternatives) or "(none)"
        print(
            f"{query}: name={profile.name}, matched_by={profile.matched_by}, "
            f"confidence={profile.confidence:.3f}, alternatives={alternatives}"
        )


if __name__ == "__main__":
    main()
