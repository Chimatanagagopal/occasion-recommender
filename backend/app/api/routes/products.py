"""Product catalog route definitions."""

from collections import Counter

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.schemas.product import Product
from app.services.catalog import Catalog, get_catalog

router = APIRouter(prefix="/api", tags=["products"])


@router.get("/products")
async def list_products(
    category: str | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    catalog: Catalog = Depends(get_catalog),
) -> dict[str, list[Product] | int]:
    """Return a page of products, optionally filtered by category label."""
    products = catalog.get_all()
    if category and category.strip():
        normalized_category = category.strip().casefold()
        products = [
            product
            for product in products
            if (product.vendor_category_desc or "").casefold() == normalized_category
        ]
    return {"items": products[offset : offset + limit], "total": len(products)}


class CategoryCount(BaseModel):
    """A category label and the number of kept catalog products in it."""

    label: str
    count: int


class CategoriesResponse(BaseModel):
    """Category labels and their product counts."""

    categories: list[CategoryCount]


@router.get("/categories", response_model=CategoriesResponse)
async def list_categories(
    catalog: Catalog = Depends(get_catalog),
) -> CategoriesResponse:
    """Return each kept category label and its product count."""
    counts = Counter(
        product.vendor_category_desc or "General" for product in catalog.get_all()
    )
    categories = [
        CategoryCount(label=label, count=count)
        for label, count in sorted(counts.items())
    ]
    return CategoriesResponse(categories=categories)
