"""Load, clean, and query the product catalog."""

import json
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.core.config import Settings, get_settings
from app.schemas.product import Product
from app.services.payload_extractor import extract_product, load_category_labels

_LETTERS_PATTERN = re.compile(r"[^\W\d_]", re.UNICODE)
_WORD_PATTERN = re.compile(r"[^\W\d_]+", re.UNICODE)
_VOWELS = frozenset("aeiou")


@dataclass(slots=True)
class CleaningReport:
    """Counts and details of catalog products removed during cleaning."""

    total_loaded: int = 0
    kept: int = 0
    low_quality_kept: int = 0
    dropped_by_reason: dict[str, int] = field(default_factory=dict)
    dropped: list[tuple[str, str]] = field(default_factory=list)

    def record_drop(self, title: str, reason: str) -> None:
        """Record one removed product and increment its reason count."""
        self.dropped_by_reason[reason] = self.dropped_by_reason.get(reason, 0) + 1
        self.dropped.append((title, reason))


def _status_drop_reason(product: Product, settings: Settings) -> str | None:
    """Drop products that do not meet the configured status and approval rules."""
    if product.status != settings.required_product_status:
        return "status_not_active"
    if settings.require_approved_products and product.is_approved is not True:
        return "not_approved"
    return None


def _title_drop_reason(product: Product, settings: Settings) -> str | None:
    """Drop products whose title is shorter than the configured minimum."""
    if len(product.title.strip()) < settings.min_title_length:
        return "title_too_short"
    return None


def _description_quality_flags(
    product: Product, settings: Settings
) -> list[str]:
    """Flag descriptions shorter than the configured minimum without dropping them."""
    if len(product.description.strip()) < settings.min_description_length:
        return ["description_too_short"]
    return []


def _placeholder_description_drop_reason(
    product: Product, settings: Settings
) -> str | None:
    """Drop descriptions containing a configured whole-word placeholder phrase."""
    description = product.description.casefold()
    for phrase in settings.placeholder_description_phrases:
        normalized_phrase = phrase.strip()
        if not normalized_phrase:
            continue
        pattern = rf"(?<!\w){re.escape(normalized_phrase)}(?!\w)"
        if re.search(pattern, description, flags=re.IGNORECASE):
            return "placeholder_description"
    return None


def _normalized_words(text: str) -> list[str]:
    """Extract case-folded words, treating a simple trailing-s plural as singular."""
    words = (word.casefold() for word in _WORD_PATTERN.findall(text))
    normalized: list[str] = []
    for word in words:
        if len(word) > 4 and word.endswith("s") and not word.endswith("ss"):
            word = word[:-1]
        normalized.append(word)
    return normalized


def _uninformative_description_drop_reason(product: Product) -> str | None:
    """Drop descriptions under three words with no title overlap.

    Punctuation is ignored and matching is case-insensitive. A simple trailing-s
    plural is normalized so titles such as "Dark chocolate" match "Chocolates".
    """
    description_words = _normalized_words(product.description)
    if len(description_words) >= 3:
        return None
    title_words = set(_normalized_words(product.title))
    if not title_words.intersection(description_words):
        return "uninformative_description"
    return None


def _gibberish_description_drop_reason(
    product: Product, settings: Settings
) -> str | None:
    """Drop descriptions with too few vowels among letters, flagging random strings."""
    letters = [
        character.casefold()
        for character in _LETTERS_PATTERN.findall(product.description)
    ]
    if not letters:
        return "gibberish_description"
    vowel_ratio = sum(character in _VOWELS for character in letters) / len(letters)
    if vowel_ratio < settings.min_description_vowel_ratio:
        return "gibberish_description"
    return None


def _price_drop_reason(product: Product, settings: Settings) -> str | None:
    """Drop products with a missing or below-minimum price."""
    if product.price is None or product.price <= settings.min_product_price:
        return "price_missing_or_too_low"
    return None


def _duplicate_drop_reason(
    product: Product, seen_product_ids: set[str]
) -> str | None:
    """Drop a product when its identifier has already been kept."""
    if product.product_id is None:
        return None
    if str(product.product_id) in seen_product_ids:
        return "duplicate_product_id"
    return None


def _drop_reason(
    product: Product, settings: Settings, seen_product_ids: set[str]
) -> str | None:
    """Return the first cleaning rule that rejects a product."""
    return (
        _status_drop_reason(product, settings)
        or _title_drop_reason(product, settings)
        or _placeholder_description_drop_reason(product, settings)
        or _gibberish_description_drop_reason(product, settings)
        or _uninformative_description_drop_reason(product)
        or _price_drop_reason(product, settings)
        or _duplicate_drop_reason(product, seen_product_ids)
    )


def _searchable_text(product: Product) -> str:
    """Combine the product fields used by the future search engine."""
    fields = (
        product.title,
        product.description,
        product.vendor_category_desc,
        product.brand,
    )
    return " ".join(value for value in fields if value).strip()


class Catalog:
    """Load a catalog once, clean its products, and provide read access."""

    def __init__(self, settings: Settings | None = None) -> None:
        """Load catalog data and category labels using the supplied settings."""
        self.settings = settings or get_settings()
        self.report = CleaningReport()
        self.category_labels = load_category_labels(self.settings.category_labels_path)
        self._products = self._load_products()
        self._products_by_id = {
            str(product.product_id): product
            for product in self._products
            if product.product_id is not None
        }

    def _read_payloads(self) -> list[Any]:
        """Read the JSON catalog and report a clear error for a missing file."""
        catalog_path = Path(self.settings.catalog_path)
        try:
            with catalog_path.open(encoding="utf-8") as catalog_file:
                payloads = json.load(catalog_file)
        except FileNotFoundError as error:
            raise FileNotFoundError(
                f"Product catalog file not found: {catalog_path}"
            ) from error

        if not isinstance(payloads, list):
            raise ValueError(f"Product catalog must be a JSON array: {catalog_path}")
        return payloads

    def _load_products(self) -> list[Product]:
        """Extract and clean catalog entries while recording each rejected item."""
        payloads = self._read_payloads()
        self.report.total_loaded = len(payloads)
        kept_products: list[Product] = []
        seen_product_ids: set[str] = set()

        for payload in payloads:
            product = extract_product(
                payload if isinstance(payload, dict) else {},
                category_labels=self.category_labels,
            )
            reason = _drop_reason(product, self.settings, seen_product_ids)
            if reason is not None:
                self.report.record_drop(product.title, reason)
                continue

            if product.product_id is not None:
                seen_product_ids.add(str(product.product_id))
            quality_flags = _description_quality_flags(product, self.settings)
            kept_product = product.model_copy(
                update={
                    "searchable_text": _searchable_text(product),
                    "low_quality": bool(quality_flags),
                    "quality_flags": quality_flags,
                }
            )
            kept_products.append(kept_product)
            self.report.kept += 1
            if kept_product.low_quality:
                self.report.low_quality_kept += 1

        return kept_products

    def get_all(self) -> list[Product]:
        """Return all kept products in catalog order."""
        return list(self._products)

    def get_by_id(self, product_id: str | int) -> Product | None:
        """Return a kept product by its identifier, if present."""
        return self._products_by_id.get(str(product_id))

    def categories(self) -> list[str]:
        """Return sorted unique category labels present in kept products."""
        return sorted(
            {
                product.vendor_category_desc
                for product in self._products
                if product.vendor_category_desc
            }
        )


@lru_cache(maxsize=1)
def get_catalog() -> Catalog:
    """Return the process-cached catalog instance for FastAPI dependencies."""
    return Catalog(get_settings())


def _print_report(report: CleaningReport) -> None:
    """Print a readable table of kept and dropped catalog products."""
    print(f"Products loaded: {report.total_loaded}")
    print(f"Products kept:   {report.kept}")
    print(f"Low-quality kept: {report.low_quality_kept}")
    print("\nDropped by reason:")
    print(f"{'Reason':<32} | {'Count':>5}")
    print(f"{'-' * 32}-+-{'-' * 5}")
    for reason, count in sorted(report.dropped_by_reason.items()):
        print(f"{reason:<32} | {count:>5}")

    print("\nDropped products:")
    print(f"{'Title':<48} | Reason")
    print(f"{'-' * 48}-+------------------------")
    for title, reason in report.dropped:
        print(f"{title:<48} | {reason}")


def main() -> None:
    """Load the configured catalog and print its cleaning report."""
    catalog = get_catalog()
    _print_report(catalog.report)


if __name__ == "__main__":
    main()
