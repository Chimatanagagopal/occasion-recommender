"""Product catalog loading and access service."""

from pathlib import Path
from typing import Any


class Catalog:
    """Load and expose product catalog data."""

    def __init__(self, catalog_path: str | Path) -> None:
        """Initialize the catalog with a local JSON path."""
        self.catalog_path = Path(catalog_path)

    def load(self) -> list[dict[str, Any]]:
        """Placeholder for catalog loading implementation."""
        return []
