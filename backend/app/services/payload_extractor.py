"""Normalize source catalog payloads using configured category labels."""

import json
import math
from collections.abc import Mapping, Sequence
import logging
from pathlib import Path
from typing import Any

from app.schemas.product import Product

logger = logging.getLogger(__name__)


def _clean_text(value: Any) -> str | None:
    """Return stripped text, or None when the value is not meaningful text."""
    if not isinstance(value, str):
        return None
    cleaned = value.strip()
    return cleaned or None


def _clean_identifier(value: Any) -> str | int | None:
    """Normalize scalar identifiers and reject malformed optional values."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        return value.strip() or None
    return None


def _clean_number(value: Any) -> float | None:
    """Convert valid numeric values to finite floats, ignoring malformed values."""
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def _clean_stock(value: Any) -> int | None:
    """Normalize stock counts without failing on invalid optional data."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str):
        try:
            return int(value.strip())
        except ValueError:
            return None
    return None


def _clean_bool(value: Any) -> bool | None:
    """Normalize common boolean representations and reject ambiguous values."""
    if isinstance(value, bool):
        return value
    if value in (0, 1):
        return bool(value)
    if isinstance(value, str):
        normalized = value.strip().casefold()
        if normalized in {"true", "1"}:
            return True
        if normalized in {"false", "0"}:
            return False
    return None


def _extract_file_urls(value: Any) -> list[str]:
    """Return HTTP(S) media URLs from common catalog file shapes."""
    if isinstance(value, str):
        values = [value]
    elif isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
        values = list(value)
    else:
        return []

    urls: list[str] = []
    for item in values:
        candidate = item.get("url") if isinstance(item, Mapping) else item
        cleaned = _clean_text(candidate)
        if cleaned is not None and cleaned.startswith(("http://", "https://")):
            urls.append(cleaned)
    return urls


def load_category_labels(path: str | Path) -> dict[str, str]:
    """Load category labels from JSON, warning and returning empty on missing files."""
    try:
        with Path(path).open(encoding="utf-8") as labels_file:
            labels = json.load(labels_file)
    except FileNotFoundError:
        logger.warning("Category labels file not found: %s", path)
        return {}

    if not isinstance(labels, dict):
        raise ValueError("Category labels JSON must contain an object.")
    return {
        category_id: label
        for category_id, label in labels.items()
        if isinstance(category_id, str) and isinstance(label, str)
    }


def extract_product(
    payload: dict[str, Any],
    category_labels: Mapping[str, str] | None = None,
) -> Product:
    """Extract a normalized product, tolerating absent or malformed optional data."""
    if not isinstance(payload, dict):
        payload = {}

    product_id = (
        _clean_identifier(payload.get("product_id"))
        or _clean_identifier(payload.get("productId"))
        or _clean_identifier(payload.get("id"))
    )
    vendor_id = (
        _clean_identifier(payload.get("vendor_id"))
        or _clean_identifier(payload.get("vendorId"))
        or _clean_identifier(payload.get("shopId"))
    )
    vendor_category = _clean_identifier(payload.get("vendor_category"))
    if vendor_category is None:
        vendor_category = _clean_identifier(payload.get("categoryId"))
    category_key = str(vendor_category) if vendor_category is not None else None

    category_description = _clean_text(payload.get("vendor_category_desc"))
    mapped_category_description = (
        _clean_text(category_labels.get(category_key))
        if category_labels is not None and category_key is not None
        else None
    )
    vendor_category_desc = category_description or mapped_category_description
    if vendor_category_desc is None:
        vendor_category_desc = "General"

    title = _clean_text(payload.get("title")) or _clean_text(payload.get("name")) or ""
    description = _clean_text(payload.get("description")) or ""
    short_description = _clean_text(payload.get("shortDescription")) or ""
    if not description:
        description = short_description
    files = _extract_file_urls(payload.get("files"))
    if not files:
        files = _extract_file_urls([payload.get("mainImage")])

    discount_percentage = _clean_number(payload.get("discount_percentage"))
    if discount_percentage is None:
        discount_percentage = _clean_number(payload.get("discountPercentage"))
    is_approved = _clean_bool(payload.get("is_approved"))
    if is_approved is None:
        is_approved = _clean_bool(payload.get("isApproved"))

    return Product(
        product_id=product_id,
        vendor_id=vendor_id,
        vendor_category=vendor_category,
        vendor_category_desc=vendor_category_desc,
        title=title,
        description=description,
        short_description=short_description,
        files=files,
        brand=_clean_text(payload.get("brand")),
        price=_clean_number(payload.get("price")),
        discount_percentage=discount_percentage,
        stock=_clean_stock(payload.get("stock")),
        status=_clean_text(payload.get("status")),
        is_approved=is_approved,
    )
