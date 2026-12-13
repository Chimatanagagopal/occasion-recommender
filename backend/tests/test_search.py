"""Tests for text processing, product documents, and BM25 search."""

import json
from pathlib import Path
from typing import Any

import pytest

from app.core.config import Settings
from app.schemas.occasion import OccasionProfile
from app.schemas.product import Product
from app.services.catalog import Catalog
from app.services.recommender.dependencies import get_recommender
from app.services.recommender.lexical import LexicalRecommender
from app.services.recommender.placeholder import PlaceholderRecommender
from app.services.ranking.hybrid import HybridRecommender
from app.services.search.documents import build_document
from app.services.search.lexical_index import LexicalIndex
from app.services.search.query_builder import build_query_tokens
from app.utils.text import stem_token, tokenize


def _settings(tmp_path: Path, **overrides: Any) -> Settings:
    """Build settings for a temporary catalog and label file."""
    return Settings(
        _env_file=None,
        catalog_path=str(tmp_path / "products.json"),
        category_labels_path=str(tmp_path / "labels.json"),
        **overrides,
    )


def _payload(
    product_id: str,
    title: str,
    category_id: str,
    description: str,
) -> dict[str, Any]:
    """Create a valid catalog payload."""
    return {
        "id": product_id,
        "categoryId": category_id,
        "name": title,
        "description": description,
        "brand": "Test Brand",
        "price": 25,
        "status": "ACTIVE",
        "isApproved": True,
    }


def _catalog(
    tmp_path: Path,
    payloads: list[dict[str, Any]],
    labels: dict[str, str] | None = None,
) -> tuple[Catalog, Settings]:
    """Write temporary catalog inputs and return a configured catalog."""
    settings = _settings(tmp_path)
    (tmp_path / "products.json").write_text(
        json.dumps(payloads),
        encoding="utf-8",
    )
    (tmp_path / "labels.json").write_text(
        json.dumps(labels or {}),
        encoding="utf-8",
    )
    return Catalog(settings), settings


def test_tokenizer_handles_stopwords_accents_and_apostrophes() -> None:
    """Tokenization strips accents, apostrophes, stopwords, and short tokens."""
    assert tokenize("The Café's gift for our A") == ["cafe", "gift"]
    assert tokenize(
        "or as at be we you can will all from so if no not but more any "
        "has have was were"
    ) == []


def test_light_stemmer_limits() -> None:
    """The stemmer pluralizes simple forms but preserves dress."""
    assert stem_token("hampers") == "hamper"
    assert stem_token("parties") == "party"
    assert stem_token("dress") == "dress"


def test_document_weights_category_label_for_flower_title(tmp_path: Path) -> None:
    """Category tokens are repeated and present for a title-only Flower product."""
    product = Product(
        product_id="flower",
        title="Flower",
        vendor_category_desc="Fresh Flowers",
        description="A fresh seasonal arrangement.",
        brand="Garden",
    )
    settings = _settings(tmp_path)

    document = build_document(product, settings)

    assert document.tokens.count("flower") == (
        settings.title_weight + settings.category_weight
    )
    assert document.tokens.count("fresh") >= settings.category_weight
    assert document.tokens.count("flower") >= settings.category_weight


def test_diwali_hampers_rank_first_and_matched_terms_are_ordered(
    tmp_path: Path,
) -> None:
    """A Diwali profile finds the category-weighted hamper document first."""
    catalog, settings = _catalog(
        tmp_path,
        [
            _payload(
                "hamper",
                "Diwali Hamper",
                "cat-hampers",
                "A festive hamper for Diwali celebrations.",
            ),
            _payload(
                "flower",
                "Flower",
                "cat-flowers",
                "A fresh seasonal flower arrangement.",
            ),
            _payload(
                "toy",
                "Soft Toy",
                "cat-toys",
                "A gentle toy for a young child.",
            ),
        ],
        {
            "cat-hampers": "Festive Hampers",
            "cat-flowers": "Fresh Flowers",
            "cat-toys": "Soft Toys",
        },
    )
    profile = OccasionProfile(
        name="Diwali",
        matched_by="exact",
        confidence=1.0,
        matched_text="Diwali",
        description="Festive gifts for the festival of lights",
        keywords=["diwali", "hamper", "festive"],
        category_boosts={},
    )
    query_tokens = build_query_tokens(profile, "Diwali")
    index = LexicalIndex(catalog, settings)

    hits = index.search(query_tokens, 5)

    assert hits[0].product_id == "hamper"
    assert hits[0].score == 1.0
    assert hits[0].matched_terms == [
        term
        for term in dict.fromkeys(query_tokens)
        if term in hits[0].matched_terms
    ]
    assert all(0.0 <= hit.score <= 1.0 for hit in hits)


def test_index_has_no_results_for_empty_or_unknown_query(tmp_path: Path) -> None:
    """Empty and unknown raw query tokens do not produce BM25 hits."""
    catalog, settings = _catalog(
        tmp_path,
        [_payload("gift", "Gift", "cat", "A thoughtful gift for someone.")],
        {"cat": "Curated Gifts"},
    )
    index = LexicalIndex(catalog, settings)

    assert index.search([], 5) == []
    assert index.search(tokenize("xyzzy"), 5) == []


def test_ties_are_stable_by_product_id(tmp_path: Path) -> None:
    """Equal BM25 scores are ordered by product ID."""
    catalog, settings = _catalog(
        tmp_path,
        [
            _payload(
                "b",
                "Gift",
                "cat-gift",
                "A thoughtful gift for someone.",
            ),
            _payload(
                "a",
                "Gift",
                "cat-gift",
                "A thoughtful gift for someone.",
            ),
            _payload(
                "c",
                "Toy",
                "cat-toy",
                "A gentle toy for a young child.",
            ),
            _payload(
                "d",
                "Watch",
                "cat-watch",
                "A stylish watch for every day.",
            ),
            _payload(
                "e",
                "Chocolate",
                "cat-chocolate",
                "A sweet chocolate for a celebration.",
            ),
        ],
        {
            "cat-gift": "Curated Gifts",
            "cat-toy": "Soft Toys",
            "cat-watch": "Watches",
            "cat-chocolate": "Chocolates",
        },
    )
    index = LexicalIndex(catalog, settings)

    hits = index.search(["gift"], 5)

    assert [hit.product_id for hit in hits] == ["a", "b"]


def test_query_builder_uses_raw_query_only_for_generic_profile() -> None:
    """A generic profile does not add its gift keywords to raw query text."""
    generic = OccasionProfile(
        name="Gift",
        matched_by="none",
        confidence=0.0,
        matched_text="xyzzy",
        description="A general-purpose gift",
        keywords=["gift", "thoughtful"],
        category_boosts={},
    )

    assert build_query_tokens(generic, "xyzzy") == ["xyzzy"]


def test_recommender_backend_selection(monkeypatch: pytest.MonkeyPatch) -> None:
    """The cached dependency chooses placeholder or BM25 by setting."""
    import app.services.recommender.dependencies as dependencies

    catalog = object()
    resolver = object()
    index = object()
    monkeypatch.setattr(dependencies, "get_catalog", lambda: catalog)
    monkeypatch.setattr(dependencies, "get_occasion_resolver", lambda: resolver)
    monkeypatch.setattr(dependencies, "get_lexical_index", lambda: index)

    monkeypatch.setattr(
        dependencies,
        "get_settings",
        lambda: Settings(
            _env_file=None,
            recommender_backend="placeholder",
        ),
    )
    get_recommender.cache_clear()
    assert isinstance(get_recommender(), PlaceholderRecommender)

    monkeypatch.setattr(
        dependencies,
        "get_settings",
        lambda: Settings(
            _env_file=None,
            recommender_backend="bm25",
        ),
    )
    get_recommender.cache_clear()
    assert isinstance(get_recommender(), LexicalRecommender)
    get_recommender.cache_clear()


def test_dense_backend_falls_back_to_bm25_when_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A dense backend falls back to BM25 when the semantic index fails."""
    import app.services.recommender.dependencies as dependencies

    class UnavailableSemanticIndex:
        available = False
        unavailable_reason = "model load failed"

    catalog = object()
    resolver = object()
    index = object()
    monkeypatch.setattr(dependencies, "get_catalog", lambda: catalog)
    monkeypatch.setattr(dependencies, "get_occasion_resolver", lambda: resolver)
    monkeypatch.setattr(dependencies, "get_lexical_index", lambda: index)
    monkeypatch.setattr(
        dependencies,
        "get_semantic_index",
        lambda: UnavailableSemanticIndex(),
    )
    monkeypatch.setattr(
        dependencies,
        "get_settings",
        lambda: Settings(
            _env_file=None,
            recommender_backend="dense",
        ),
    )

    get_recommender.cache_clear()
    assert isinstance(get_recommender(), LexicalRecommender)
    get_recommender.cache_clear()


def test_default_backend_selects_hybrid(monkeypatch: pytest.MonkeyPatch) -> None:
    """The default backend wires the hybrid recommender without model startup."""
    from types import SimpleNamespace

    import app.services.recommender.dependencies as dependencies

    monkeypatch.setattr(dependencies, "get_catalog", lambda: object())
    monkeypatch.setattr(
        dependencies,
        "get_occasion_resolver",
        lambda: SimpleNamespace(occasions=[]),
    )
    monkeypatch.setattr(dependencies, "get_lexical_index", lambda: object())
    monkeypatch.setattr(
        dependencies,
        "get_semantic_index",
        lambda: SimpleNamespace(available=False),
    )
    monkeypatch.setattr(
        dependencies,
        "get_settings",
        lambda: Settings(_env_file=None),
    )

    get_recommender.cache_clear()
    recommender = get_recommender()
    get_recommender.cache_clear()

    assert isinstance(recommender, HybridRecommender)
