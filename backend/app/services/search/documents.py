"""Build weighted token documents for catalog products."""

from pydantic import BaseModel

from app.core.config import Settings
from app.schemas.product import Product
from app.utils.text import tokenize


class ProductDocument(BaseModel):
    """A product identifier and its weighted lexical tokens."""

    product_id: str
    tokens: list[str]


def build_document(product: Product, settings: Settings) -> ProductDocument:
    """Build a weighted document from title, category, brand, and description."""
    title_tokens = tokenize(product.title)
    category_tokens = tokenize(product.vendor_category_desc or "")
    brand_tokens = tokenize(product.brand or "")
    description_tokens = tokenize(product.description)

    tokens = (
        title_tokens * settings.title_weight
        + category_tokens * settings.category_weight
        + brand_tokens
        + description_tokens
    )
    return ProductDocument(
        product_id=str(product.product_id),
        tokens=tokens,
    )
