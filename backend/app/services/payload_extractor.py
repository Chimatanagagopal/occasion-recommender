"""Payload extraction helpers for alternate catalog field names."""

from typing import Any


def extract_payload_fields(payload: dict[str, Any]) -> dict[str, Any]:
    """Extract normalized fields using the assignment's chained fallbacks."""
    product_id = payload.get("product_id") or payload.get("productId")
    vendor_id = payload.get("vendor_id") or payload.get("vendorId")
    vendor_category = payload.get("vendor_category")
    vendor_category_desc = payload.get("vendor_category_desc")
    title = payload.get("title", "")
    description = payload.get("description", "")
    files = payload.get("files", [])

    return {
        "product_id": product_id,
        "vendor_id": vendor_id,
        "vendor_category": vendor_category,
        "vendor_category_desc": vendor_category_desc,
        "title": title,
        "description": description,
        "files": files,
    }
