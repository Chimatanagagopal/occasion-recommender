"""Tests for catalog loading, cleaning, and query helpers."""

import json
from pathlib import Path
from typing import Any

import pytest

from app.core.config import Settings
from app.services.catalog import Catalog


def _valid_payload(**overrides: Any) -> dict[str, Any]:
    """Build a catalog payload that passes every default cleaning rule."""
    payload: dict[str, Any] = {
        "id": "product-1",
        "shopId": "vendor-1",
        "categoryId": "category-1",
        "name": "Fresh Rose Bouquet",
        "description": (
            "A beautiful bouquet made with fresh roses for thoughtful gifts."
        ),
        "brand": "Garden House",
        "price": "25.50",
        "status": "ACTIVE",
        "isApproved": True,
    }
    payload.update(overrides)
    return payload


def _catalog(
    tmp_path: Path,
    payloads: list[dict[str, Any]],
    category_labels: dict[str, str] | None = None,
    **settings_overrides: Any,
) -> Catalog:
    """Write temporary catalog inputs and return a configured Catalog."""
    catalog_path = tmp_path / "products.json"
    labels_path = tmp_path / "category_labels.json"
    catalog_path.write_text(json.dumps(payloads), encoding="utf-8")
    labels_path.write_text(
        json.dumps(category_labels or {}), encoding="utf-8"
    )
    settings = Settings(
        _env_file=None,
        catalog_path=str(catalog_path),
        category_labels_path=str(labels_path),
        **settings_overrides,
    )
    return Catalog(settings)


@pytest.mark.parametrize(
    ("overrides", "reason"),
    [
        ({"status": "DRAFT"}, "status_not_active"),
        ({"isApproved": False}, "not_approved"),
    ],
)
def test_drops_inactive_or_unapproved_products(
    tmp_path: Path, overrides: dict[str, Any], reason: str
) -> None:
    """Products must be active and approved to remain in the catalog."""
    catalog = _catalog(tmp_path, [_valid_payload(**overrides)])

    assert catalog.get_all() == []
    assert catalog.report.dropped_by_reason == {reason: 1}


def test_drops_titles_shorter_than_minimum(tmp_path: Path) -> None:
    """Titles below the configured length are reported and dropped."""
    catalog = _catalog(tmp_path, [_valid_payload(name="AB")])

    assert catalog.report.dropped == [("AB", "title_too_short")]


def test_keeps_short_descriptions_with_quality_flag(tmp_path: Path) -> None:
    """Descriptions below the configured length are marked rather than dropped."""
    catalog = _catalog(
        tmp_path, [_valid_payload(description="Fresh roses")]
    )
    product = catalog.get_by_id("product-1")

    assert product is not None
    assert product.low_quality is True
    assert product.quality_flags == ["description_too_short"]
    assert catalog.report.dropped == []
    assert catalog.report.kept == 1
    assert catalog.report.low_quality_kept == 1


def test_keeps_couple_perfumes_description_containing_created(
    tmp_path: Path,
) -> None:
    """A legitimate product description is not rejected for using 'created'."""
    catalog = _catalog(
        tmp_path,
        [
            _valid_payload(
                name="Couple Perfumes",
                description="Couple perfumes created for a wonderful gifting experience.",
            )
        ],
    )

    assert catalog.get_by_id("product-1") is not None
    assert catalog.report.dropped == []


def test_still_drops_created_by_placeholder_phrase(tmp_path: Path) -> None:
    """The more specific configured phrase 'created by' remains a placeholder."""
    catalog = _catalog(
        tmp_path,
        [
            _valid_payload(
                description="This product was created by our team for gifting."
            )
        ],
    )

    assert catalog.report.dropped == [
        ("Fresh Rose Bouquet", "placeholder_description")
    ]


def test_drops_short_description_without_title_word_overlap(
    tmp_path: Path,
) -> None:
    """Short descriptions unrelated to their title are marked uninformative."""
    catalog = _catalog(
        tmp_path,
        [
            _valid_payload(
                name="for jewellery",
                description="deepesh created",
            )
        ],
    )

    assert catalog.report.dropped == [
        ("for jewellery", "uninformative_description")
    ]


def test_keeps_short_description_sharing_a_title_word(
    tmp_path: Path,
) -> None:
    """A short description with a title-word match is retained as low quality."""
    catalog = _catalog(
        tmp_path,
        [
            _valid_payload(
                name="Dark chocolate",
                description="Chocolates",
            )
        ],
    )
    product = catalog.get_by_id("product-1")

    assert product is not None
    assert product.low_quality is True
    assert product.quality_flags == ["description_too_short"]
    assert catalog.report.dropped == []


def test_drops_placeholder_descriptions_by_whole_phrase(tmp_path: Path) -> None:
    """Configured placeholder phrases match as whole words, case-insensitively."""
    catalog = _catalog(
        tmp_path,
        [
            _valid_payload(
                description="This is a TEST item made for gifting to friends."
            )
        ],
    )

    assert catalog.report.dropped[0][1] == "placeholder_description"


def test_drops_gibberish_descriptions_by_vowel_ratio(tmp_path: Path) -> None:
    """Consonant-heavy descriptions fail the configured vowel-ratio heuristic."""
    catalog = _catalog(
        tmp_path,
        [_valid_payload(description="gcdyuvdcbdjhbc xyz qrtt")],
    )

    assert catalog.report.dropped[0][1] == "gibberish_description"


@pytest.mark.parametrize("price", [None, "1"])
def test_drops_missing_or_low_prices(tmp_path: Path, price: Any) -> None:
    """Missing prices and prices at or below the configured minimum are dropped."""
    catalog = _catalog(tmp_path, [_valid_payload(price=price)])

    assert catalog.report.dropped[0][1] == "price_missing_or_too_low"


def test_drops_duplicate_product_ids_and_keeps_first(tmp_path: Path) -> None:
    """The first valid occurrence of an identifier is retained."""
    catalog = _catalog(
        tmp_path,
        [
            _valid_payload(name="First Rose Bouquet"),
            _valid_payload(name="Second Rose Bouquet"),
        ],
    )

    assert len(catalog.get_all()) == 1
    assert catalog.get_by_id("product-1").title == "First Rose Bouquet"
    assert catalog.report.dropped == [
        ("Second Rose Bouquet", "duplicate_product_id")
    ]


def test_missing_catalog_file_raises_clear_error(tmp_path: Path) -> None:
    """A missing product catalog raises an explicit file error."""
    settings = Settings(
        _env_file=None,
        catalog_path=str(tmp_path / "missing-products.json"),
        category_labels_path=str(tmp_path / "missing-labels.json"),
    )

    with pytest.raises(
        FileNotFoundError, match="Product catalog file not found"
    ):
        Catalog(settings)


def test_searchable_text_includes_category_label_and_is_not_serialized(
    tmp_path: Path,
) -> None:
    """Kept products combine search fields without exposing the field in JSON."""
    catalog = _catalog(
        tmp_path,
        [_valid_payload()],
        category_labels={"category-1": "Fresh Flowers"},
    )
    product = catalog.get_by_id("product-1")

    assert product is not None
    assert "Fresh Flowers" in product.searchable_text
    assert product.searchable_text == (
        "Fresh Rose Bouquet A beautiful bouquet made with fresh roses for "
        "thoughtful gifts. Fresh Flowers Garden House"
    )
    assert "searchable_text" not in product.model_dump()
    assert "low_quality" not in product.model_dump()
    assert "quality_flags" in product.model_dump()
    assert catalog.categories() == ["Fresh Flowers"]
    assert catalog.report.total_loaded == 1
    assert catalog.report.kept == 1
