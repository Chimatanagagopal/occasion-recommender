"""Product catalog route definitions."""

from fastapi import APIRouter

router = APIRouter(prefix="/api", tags=["products"])


@router.get("/products")
async def list_products() -> dict[str, list]:
    """Reserve the product endpoint for later implementation."""
    return {"products": []}
