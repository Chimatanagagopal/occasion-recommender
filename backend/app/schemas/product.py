"""Product catalog response schemas."""

from typing import Any

from pydantic import BaseModel, Field


class Product(BaseModel):
    """Normalized product returned by API endpoints."""

    product_id: str | int | None = None
    vendor_id: str | int | None = None
    vendor_category: str | None = None
    vendor_category_desc: str | None = None
    title: str = ""
    description: str = ""
    files: list[Any] = Field(default_factory=list)
