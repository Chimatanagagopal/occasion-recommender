"""Tests for product payload normalization and configured category labels."""

from pathlib import Path

from app.schemas.product import Product
from app.services.payload_extractor import extract_product, load_category_labels


def test_extracts_pdf_style_payload_and_prefers_pdf_field_names() -> None:
    """PDF field names take precedence over product-catalog alternatives."""
    product = extract_product(
        {
            "product_id": "pdf-id",
            "productId": "camel-id",
            "vendor_id": "pdf-vendor",
            "vendorId": "camel-vendor",
            "vendor_category": "pdf-category",
            "vendor_category_desc": "PDF category",
            "title": "PDF title",
            "description": "PDF description",
            "files": ["https://example.com/image.jpg"],
        }
    )

    assert product.product_id == "pdf-id"
    assert product.vendor_id == "pdf-vendor"
    assert product.vendor_category == "pdf-category"
    assert product.vendor_category_desc == "PDF category"
    assert product.title == "PDF title"
    assert product.description == "PDF description"
    assert product.files == ["https://example.com/image.jpg"]


def test_extracts_products_json_fields_and_normalizes_optional_values() -> None:
    """Catalog-specific fields map into the normalized product model."""
    product = extract_product(
        {
            "id": "product-1",
            "shopId": "vendor-1",
            "categoryId": "category-1",
            "name": "  Dark Chocolate  ",
            "description": "Description",
            "mainImage": " https://example.com/chocolate.jpg ",
            "brand": "Brand",
            "price": "499.50",
            "discountPercentage": "10",
            "stock": 12,
            "status": "ACTIVE",
            "isApproved": True,
            "unused_extra": "ignored",
        }
    )

    assert product.product_id == "product-1"
    assert product.vendor_id == "vendor-1"
    assert product.vendor_category == "category-1"
    assert product.title == "Dark Chocolate"
    assert product.files == ["https://example.com/chocolate.jpg"]
    assert product.brand == "Brand"
    assert product.price == 499.5
    assert product.discount_percentage == 10.0
    assert product.stock == 12
    assert product.status == "ACTIVE"
    assert product.is_approved is True


def test_missing_fields_return_model_defaults() -> None:
    """Missing payload fields are represented by safe defaults."""
    product = extract_product({})

    assert isinstance(product, Product)
    assert product.product_id is None
    assert product.vendor_category_desc == "General"
    assert product.title == ""
    assert product.description == ""
    assert product.files == []
    assert product.price is None
    assert product.stock is None


def test_none_payload_returns_model_defaults() -> None:
    """A null payload is treated as an empty catalog record."""
    product = extract_product(None)  # type: ignore[arg-type]

    assert product.title == ""
    assert product.files == []


def test_bad_optional_values_do_not_raise() -> None:
    """Malformed or null optional values are safely discarded."""
    product = extract_product(
        {
            "id": [],
            "shopId": {},
            "categoryId": None,
            "name": None,
            "description": None,
            "files": None,
            "mainImage": None,
            "brand": 12,
            "price": "not-a-price",
            "discountPercentage": "unknown",
            "stock": "unknown",
            "isApproved": "unknown",
        }
    )

    assert product.product_id is None
    assert product.vendor_id is None
    assert product.title == ""
    assert product.description == ""
    assert product.files == []
    assert product.brand is None
    assert product.price is None
    assert product.discount_percentage is None
    assert product.stock is None
    assert product.is_approved is None


def test_empty_description_falls_back_to_short_description() -> None:
    """An empty or whitespace-only description uses shortDescription."""
    product = extract_product(
        {"description": "   ", "shortDescription": "  Short copy  "}
    )

    assert product.description == "Short copy"


def test_empty_product_fields_fall_back_to_alternate_fields() -> None:
    """Whitespace-only preferred fields do not hide meaningful fallback values."""
    product = extract_product(
        {
            "product_id": " ",
            "productId": " product-2 ",
            "vendor_id": "",
            "vendorId": "vendor-2",
            "title": " ",
            "name": "  Gift Box ",
            "vendor_category": " ",
            "categoryId": "category-2",
            "vendor_category_desc": " ",
            "discount_percentage": " ",
            "discountPercentage": "5",
        }
    )

    assert product.product_id == "product-2"
    assert product.vendor_id == "vendor-2"
    assert product.title == "Gift Box"
    assert product.vendor_category == "category-2"
    assert product.vendor_category_desc == "General"
    assert product.discount_percentage == 5.0


def test_extract_product_uses_category_label_mapping() -> None:
    """A configured category label is used when the payload has no description."""
    product = extract_product(
        {"categoryId": "category-3", "name": "Rose"},
        category_labels={"category-3": "Fresh Flowers"},
    )

    assert product.vendor_category_desc == "Fresh Flowers"


def test_extract_product_uses_general_when_category_mapping_misses() -> None:
    """Unknown categories receive the stable General label."""
    product = extract_product(
        {"categoryId": "missing-category"},
        category_labels={"known-category": "Chocolates"},
    )

    assert product.vendor_category_desc == "General"


def test_payload_category_description_precedes_mapping() -> None:
    """A category description supplied by the payload overrides configured labels."""
    product = extract_product(
        {
            "categoryId": "category-4",
            "vendor_category_desc": "Payload label",
        },
        category_labels={"category-4": "Mapped label"},
    )

    assert product.vendor_category_desc == "Payload label"


def test_load_category_labels_returns_empty_and_warns_when_missing(
    tmp_path, caplog
) -> None:
    """A missing category-label file is logged and treated as an empty mapping."""
    labels = load_category_labels(tmp_path / "missing.json")

    assert labels == {}
    assert "Category labels file not found" in caplog.text


def test_load_category_labels_reads_supplied_mapping() -> None:
    """The supplied mapping file loads without relying on fixed category IDs."""
    labels_path = Path(__file__).resolve().parents[1] / "data" / "category_labels.json"

    labels = load_category_labels(labels_path)

    assert labels
    assert "Chocolates" in labels.values()


def test_extract_file_urls_only_returns_http_urls() -> None:
    """Only HTTP and HTTPS URLs are exposed as product media."""
    product = extract_product(
        {
            "files": [
                "https://example.com/image.jpg",
                "http://example.com/image.png",
                "file:///local/image.jpg",
                "/relative/image.jpg",
                "not a URL",
            ]
        }
    )

    assert product.files == [
        "https://example.com/image.jpg",
        "http://example.com/image.png",
    ]
