"""Tests for occasion knowledge loading and query resolution."""

import json
import logging
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.services.catalog import Catalog, get_catalog
from app.services.occasion_resolver import (
    OccasionResolver,
    get_occasion_resolver,
)
from app.services.occasions import load_occasions


def _occasion(
    name: str,
    aliases: list[str],
    category_boosts: dict[str, float] | None = None,
    keywords: list[str] | None = None,
) -> dict[str, Any]:
    """Create an occasion knowledge entry for focused test files."""
    return {
        "name": name,
        "featured": True,
        "aliases": aliases,
        "description": f"A thoughtful gift for {name}",
        "keywords": keywords if keywords is not None else [name.casefold()],
        "category_boosts": category_boosts or {},
    }


def _knowledge(
    occasions: list[dict[str, Any]],
    generic: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Create a complete occasion knowledge payload."""
    return {
        "version": 1,
        "generic": generic
        or {
            "name": "Gift",
            "description": "A general gift",
            "keywords": ["gift"],
            "category_boosts": {},
        },
        "occasions": occasions,
    }


def _write_knowledge(tmp_path: Path, payload: dict[str, Any]) -> Path:
    """Write a temporary occasion knowledge JSON file."""
    path = tmp_path / "occasions.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


@pytest.fixture
def resolver(tmp_path: Path) -> OccasionResolver:
    """Load a small occasion knowledge file for resolver tests."""
    payload = _knowledge(
        [
            _occasion("Birthday", ["bday", "b day", "birth day"]),
            _occasion("Wedding", ["marriage", "wedding gift"]),
            _occasion("Anniversary", ["anniv", "years together"]),
            _occasion("Valentine's Day", ["valentines", "valentine day"]),
            _occasion("Raksha Bandhan", ["rakhi", "brother sister"]),
        ]
    )
    path = _write_knowledge(tmp_path, payload)
    return OccasionResolver(path, catalog=None)


@pytest.mark.parametrize(
    ("query", "name", "matched_by"),
    [
        ("b'day", "Birthday", "alias"),
        ("Valentine's Day!!", "Valentine's Day", "exact"),
        ("birthdy", "Birthday", "fuzzy"),
        ("anniversery", "Anniversary", "fuzzy"),
        (
            "gift for my sister's wedding",
            "Wedding",
            "contains",
        ),
        ("Rakhi", "Raksha Bandhan", "alias"),
    ],
)
def test_resolver_matches(
    resolver: OccasionResolver,
    query: str,
    name: str,
    matched_by: str,
) -> None:
    """Alias, exact, fuzzy, containment, and apostrophe cases resolve."""
    profile = resolver.resolve(query)

    assert profile.name == name
    assert profile.matched_by == matched_by


@pytest.mark.parametrize("query", ["baby naming ceremony", "xyzzy"])
def test_unknown_queries_return_generic(
    resolver: OccasionResolver, query: str
) -> None:
    """Unknown inputs return the generic Gift profile."""
    profile = resolver.resolve(query)

    assert profile.name == "Gift"
    assert profile.matched_by == "none"
    assert profile.confidence == 0.0


def test_short_phrase_does_not_match_inside_long_word(
    tmp_path: Path,
) -> None:
    """A three-letter alias fragment is not treated as contained text."""
    payload = _knowledge(
        [
            _occasion("Test", ["ann"]),
        ]
    )
    path = _write_knowledge(tmp_path, payload)
    knowledge_resolver = OccasionResolver(path)

    assert knowledge_resolver.resolve("canniversary").matched_by == "none"


def test_accent_and_case_normalisation(tmp_path: Path) -> None:
    """Accents and letter case are ignored during exact matching."""
    path = _write_knowledge(
        tmp_path,
        _knowledge([_occasion("Résumé", ["celebration"])])
    )
    resolver = OccasionResolver(path)

    profile = resolver.resolve("RÉSUMÉ")

    assert profile.name == "Résumé"
    assert profile.matched_by == "exact"


def test_duplicate_alias_fails(tmp_path: Path) -> None:
    """Aliases shared by two occasions are rejected during loading."""
    path = _write_knowledge(
        tmp_path,
        _knowledge(
            [
                _occasion("Birthday", ["party"]),
                _occasion("Office Party", ["party"]),
            ]
        )
    )

    with pytest.raises(ValueError, match="used by both"):
        load_occasions(path)


def test_duplicate_name_fails(tmp_path: Path) -> None:
    """Duplicate names that normalize to the same text fail clearly."""
    path = _write_knowledge(
        tmp_path,
        _knowledge(
            [
                _occasion("Valentine's Day", ["love"]),
                _occasion("Valentines Day", ["romance"]),
            ]
        )
    )

    with pytest.raises(ValueError, match="Duplicate occasion name"):
        load_occasions(path)


def test_out_of_range_weight_fails(tmp_path: Path) -> None:
    """Category boost weights outside zero to one are rejected."""
    path = _write_knowledge(
        tmp_path,
        _knowledge(
            [_occasion("Birthday", ["bday"], {"Chocolates": 1.2})]
        )
    )

    with pytest.raises(ValueError, match="between 0 and 1"):
        load_occasions(path)


def test_related_names_warn_when_unknown_but_do_not_fail(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Related occasion names are validated with warnings rather than errors."""
    birthday = _occasion("Birthday", ["bday"])
    birthday["related"] = ["Wedding", "Unknown Occasion"]
    path = _write_knowledge(
        tmp_path,
        _knowledge(
            [
                birthday,
                _occasion("Wedding", ["marriage"]),
            ]
        ),
    )

    with caplog.at_level(logging.WARNING):
        knowledge = load_occasions(path)

    assert knowledge.occasions[0].related == ["Wedding", "Unknown Occasion"]
    assert "references unknown related occasion 'Unknown Occasion'" in caplog.text
    resolver = OccasionResolver(path, knowledge=knowledge)
    assert resolver.resolve("bday").related == ["Wedding", "Unknown Occasion"]


def test_unknown_category_only_warns(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Unknown category boosts log warnings instead of failing startup."""
    path = _write_knowledge(
        tmp_path,
        _knowledge(
            [_occasion("Birthday", ["bday"], {"Unknown Category": 0.8})]
        )
    )

    with caplog.at_level(logging.WARNING):
        load_occasions(path, catalog_categories={"Chocolates"})

    assert "Unknown Category" in caplog.text


def test_empty_category_boosts_load_and_resolve(tmp_path: Path) -> None:
    """An occasion with no category boosts remains valid and silent."""
    path = _write_knowledge(
        tmp_path,
        _knowledge([_occasion("Graduation", ["graduate"], {}, [])])
    )

    knowledge = load_occasions(path)
    occasion = knowledge.occasions[0]
    resolver = OccasionResolver(path)

    assert occasion.category_boosts == {}
    assert resolver.resolve("graduate").name == "Graduation"


def test_featured_api_shape_is_unchanged(tmp_path: Path) -> None:
    """The occasions list contains only featured names in file order."""
    payload = _knowledge(
        [
            _occasion("Birthday", ["bday"]),
            {
                **_occasion("Retirement", ["retire"]),
                "featured": False,
            },
            _occasion("Wedding", ["marriage"]),
        ]
    )
    occasions_path = _write_knowledge(tmp_path, payload)
    catalog_path = tmp_path / "products.json"
    labels_path = tmp_path / "labels.json"
    catalog_path.write_text("[]", encoding="utf-8")
    labels_path.write_text("{}", encoding="utf-8")
    settings = Settings(
        _env_file=None,
        catalog_path=str(catalog_path),
        category_labels_path=str(labels_path),
        occasions_path=str(occasions_path),
    )
    catalog = Catalog(settings)
    app = create_app(settings)
    app.state.semantic_index = SimpleNamespace(available=False)
    app.dependency_overrides[get_catalog] = lambda: catalog
    app.dependency_overrides[get_occasion_resolver] = lambda: OccasionResolver(
        occasions_path,
        catalog=catalog,
    )

    with TestClient(app) as client:
        response = client.get("/api/occasions")

    assert response.status_code == 200
    assert response.json() == {"occasions": ["Birthday", "Wedding"]}


def test_resolve_endpoint_empty_query_has_standard_error(tmp_path: Path) -> None:
    """An empty resolve query returns the shared validation error shape."""
    occasions_path = _write_knowledge(
        tmp_path,
        _knowledge([_occasion("Birthday", ["bday"])])
    )
    catalog_path = tmp_path / "products.json"
    labels_path = tmp_path / "labels.json"
    catalog_path.write_text("[]", encoding="utf-8")
    labels_path.write_text("{}", encoding="utf-8")
    settings = Settings(
        _env_file=None,
        catalog_path=str(catalog_path),
        category_labels_path=str(labels_path),
        occasions_path=str(occasions_path),
    )
    catalog = Catalog(settings)
    app = create_app(settings)
    app.state.semantic_index = SimpleNamespace(available=False)
    app.dependency_overrides[get_catalog] = lambda: catalog
    app.dependency_overrides[get_occasion_resolver] = lambda: OccasionResolver(
        occasions_path,
        catalog=catalog,
    )

    with TestClient(app) as client:
        response = client.get("/api/occasions/resolve?q=%20%20")

    assert response.status_code == 422
    assert set(response.json()) == {"error"}
    assert response.json()["error"]["code"] == "validation_error"
