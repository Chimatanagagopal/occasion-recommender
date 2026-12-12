"""Compare placeholder and BM25 top results for representative occasions."""

from app.services.catalog import get_catalog
from app.services.occasion_resolver import get_occasion_resolver
from app.services.recommender.lexical import LexicalRecommender
from app.services.recommender.placeholder import PlaceholderRecommender
from app.services.search.lexical_index import get_lexical_index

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


def _print_results(label: str, results: list) -> None:
    """Print one recommender's top five product titles and categories."""
    print(f"\n{label}")
    if not results:
        print("(no results)")
        return
    for index, result in enumerate(results[:5], start=1):
        product = result.product
        category = product.vendor_category_desc or "General"
        print(f"{index}. {product.title} [{category}]")


def main() -> None:
    """Compare placeholder and BM25 recommender output for each query."""
    catalog = get_catalog()
    placeholder = PlaceholderRecommender(catalog)
    lexical = LexicalRecommender(
        resolver=get_occasion_resolver(),
        index=get_lexical_index(),
        catalog=catalog,
    )

    for query in QUERIES:
        print(f"\n=== {query} ===")
        _print_results("Placeholder", placeholder.recommend(query, 5))
        _print_results("BM25", lexical.recommend(query, 5))


if __name__ == "__main__":
    main()
