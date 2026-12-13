"""Build natural-language product text for dense embeddings."""

from app.schemas.product import Product


def build_embedding_text(product: Product) -> str:
    """Build and truncate the natural-language embedding text."""
    description = product.description or product.short_description
    text = (
        f"{product.title}. "
        f"{product.vendor_category_desc or 'General'}. "
        f"{description}"
    )
    return text[:500]
