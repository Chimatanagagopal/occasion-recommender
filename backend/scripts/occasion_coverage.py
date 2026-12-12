"""Report coverage gaps in occasion category merchandising boosts."""

from app.core.config import get_settings
from app.services.catalog import get_catalog
from app.services.occasions import load_occasions


def main() -> None:
    """Print catalog and occasion category coverage gaps; always exit successfully."""
    settings = get_settings()
    catalog = get_catalog()
    knowledge = load_occasions(
        settings.occasions_path,
        catalog_categories=catalog.categories(),
    )
    catalog_categories = set(catalog.categories())
    boost_categories = {
        category
        for occasion in knowledge.occasions
        for category in occasion.category_boosts
    }

    print("Catalog categories with no occasion boosts:")
    for category in sorted(catalog_categories - boost_categories):
        print(f"- {category}")

    print("\nBoost keys pointing at categories not in the catalog:")
    for category in sorted(boost_categories - catalog_categories):
        print(f"- {category}")

    print("\nOccasions with no boosts:")
    for occasion in knowledge.occasions:
        if not occasion.category_boosts:
            print(f"- {occasion.name}")


if __name__ == "__main__":
    main()
