"""Tests for title-label loading, ranking metrics, and evaluation reports."""

import json
import math
from pathlib import Path

import pytest

from app.core.config import Settings
from app.schemas.product import Product
from app.services.catalog import Catalog
from app.services.embeddings.embedder import FakeEmbedder
from app.services.evaluation.labels import (
    load_evaluation_labels,
    normalize_title,
)
from app.services.evaluation.metrics import (
    RankingMetrics,
    empty_correct,
    evaluate_ranking,
    grouped_mean_metrics,
)
from app.services.occasion_resolver import OccasionResolver
from app.services.occasion_semantic import SemanticOccasionFallback
from app.services.occasions import load_occasions
from app.services.search.semantic_index import SemanticIndex
from scripts.evaluate import (
    build_systems,
    build_tuning_grid,
    build_unknown_similarity_table,
    run_evaluation,
)


def _product(product_id: str, title: str) -> Product:
    """Create a small cleaned-catalog product."""
    return Product(product_id=product_id, title=title)


def _write_labels(path: Path, payload: dict) -> Path:
    """Write a small labels fixture."""
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_metrics_match_hand_calculated_values() -> None:
    """Precision, recall, graded nDCG, and MRR use the specified formulas."""
    ranked = [2, 0, 1, 0, 0, 0, 0, 0, 0, 0]
    relevant = [2, 2, 1]

    metrics = evaluate_ranking(ranked, relevant)
    ideal_dcg = 2 + 2 / math.log2(3) + 1 / math.log2(4)

    assert metrics.precision_at_5 == pytest.approx(2 / 5)
    assert metrics.recall_at_10 == pytest.approx(2 / 3)
    assert metrics.ndcg_at_10 == pytest.approx(2.5 / ideal_dcg)
    assert metrics.mrr == 1.0
    assert evaluate_ranking([0, 0, 1], relevant).mrr == pytest.approx(1 / 3)
    assert evaluate_ranking([0] * 10 + [1], relevant).mrr == 0.0


def test_title_normalization_collapses_whitespace_and_matches_duplicates(
    tmp_path: Path,
) -> None:
    """Normalized labels match spaced titles and every duplicate title."""
    path = _write_labels(
        tmp_path / "labels.json",
        {
            "queries": [
                {
                    "query": "Christmas",
                    "relevant": {
                        "2": ["Christmas Dry fruits hampers", "Flower"],
                    },
                }
            ],
            "expect_empty": [],
        },
    )
    products = [
        _product("christmas", "Christmas  Dry fruits hampers"),
        _product("flower-1", "Flower"),
        _product("flower-2", "Flower"),
    ]

    labels = load_evaluation_labels(path, products)
    query = labels.queries[0]

    assert normalize_title("  Flower\t  ") == "flower"
    assert labels.unmatched_titles == ()
    assert query.grades_by_product_id == {
        "christmas": 2,
        "flower-1": 2,
        "flower-2": 2,
    }
    assert query.relevant_grades == (2, 2, 2)


def test_unmatched_titles_warn_without_crashing(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Unknown labels are retained as a warning and excluded from relevance."""
    path = _write_labels(
        tmp_path / "labels.json",
        {
            "queries": [
                {
                    "query": "Birthday",
                    "relevant": {"2": ["Missing Product"]},
                }
            ]
        },
    )

    labels = load_evaluation_labels(path, [_product("p1", "Other Product")])

    assert labels.unmatched_titles == ("Missing Product",)
    assert "Missing Product" in caplog.text
    assert labels.queries[0].relevant_grades == ()


def test_empty_correct_fraction_and_held_out_grouping() -> None:
    """Empty-correct is a fraction and query means split by held-out status."""
    assert empty_correct([True, False, True]) == pytest.approx(2 / 3)

    known = RankingMetrics(0.2, 0.3, 0.4, 0.5)
    held_out = RankingMetrics(0.6, 0.7, 0.8, 0.9)
    groups = grouped_mean_metrics(
        {"known-query": known, "held-query": held_out},
        {"known-query": False, "held-query": True},
    )

    assert groups["known"] == known
    assert groups["held_out"] == held_out
    assert groups["all"].precision_at_5 == pytest.approx(0.4)
    assert groups["all"].mrr == pytest.approx(0.7)


def test_eval_labels_remove_rose_and_include_all_empty_queries() -> None:
    """The shipped labels omit unavailable rose and include the added nonsense."""
    labels_path = (
        Path(__file__).resolve().parents[1] / "data" / "eval" / "labels.json"
    )
    payload = json.loads(labels_path.read_text(encoding="utf-8"))
    title_labels = [
        title
        for query in payload["queries"]
        for titles in query["relevant"].values()
        for title in titles
    ]

    assert not any(title.casefold() == "rose" for title in title_labels)
    assert payload["expect_empty"] == [
        "xyzzy",
        "asdf",
        "asdfgh",
        "qwerty",
        "lorem ipsum dolor",
        "blah blah",
    ]


def test_evaluate_smoke_with_small_fixture_catalog(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """All four systems run on a tiny catalog with a deterministic fake embedder."""
    catalog_path = tmp_path / "products.json"
    categories_path = tmp_path / "categories.json"
    occasions_path = tmp_path / "occasions.json"
    catalog_path.write_text(
        json.dumps(
            [
                {
                    "id": "p1",
                    "categoryId": "books",
                    "name": "Birthday Book",
                    "description": "A carefully crafted book for birthday celebrations.",
                    "price": 25,
                    "status": "ACTIVE",
                    "isApproved": True,
                },
                {
                    "id": "p2",
                    "categoryId": "books",
                    "name": "Wedding Book",
                    "description": "A carefully crafted book for wedding celebrations.",
                    "price": 25,
                    "status": "ACTIVE",
                    "isApproved": True,
                },
            ]
        ),
        encoding="utf-8",
    )
    categories_path.write_text(json.dumps({"books": "Books"}), encoding="utf-8")
    occasions_path.write_text(
        json.dumps(
            {
                "version": 1,
                "generic": {
                    "name": "General",
                    "description": "General occasion recommendations.",
                    "keywords": ["general"],
                    "category_boosts": {},
                },
                "occasions": [
                    {
                        "name": "Birthday",
                        "aliases": [],
                        "description": "A birthday celebration.",
                        "keywords": ["birthday", "party"],
                        "category_boosts": {"Books": 0.8},
                    },
                    {
                        "name": "Wedding",
                        "aliases": [],
                        "description": "A wedding celebration.",
                        "keywords": ["wedding", "marriage"],
                        "category_boosts": {"Books": 0.8},
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    settings = Settings(
        _env_file=None,
        vector_backend="faiss",
        pinecone_api_key="",
        catalog_path=str(catalog_path),
        category_labels_path=str(categories_path),
        occasions_path=str(occasions_path),
        embedding_dimension=8,
        embedding_cache_dir=str(tmp_path / "cache"),
        min_final_score=0.0,
    )
    catalog = Catalog(settings)
    products = catalog.get_all()
    embedder = FakeEmbedder(dimension=settings.embedding_dimension)
    semantic_index = SemanticIndex(
        catalog,
        embedder,
        cache_dir=str(tmp_path / "cache"),
        query_cache_size=settings.embedding_cache_size,
        vector_backend="faiss",
        pinecone_api_key="",
    )
    knowledge = load_occasions(occasions_path, catalog.categories())
    fallback = SemanticOccasionFallback(
        knowledge.occasions,
        embedder,
        threshold=settings.occasion_semantic_threshold,
        is_available=lambda: semantic_index.available,
    )
    resolver = OccasionResolver(
        occasions_path,
        catalog=catalog,
        fallback=fallback,
        knowledge=knowledge,
    )
    systems = build_systems(
        catalog,
        settings,
        resolver,
        semantic_index,
        ablation=True,
    )
    boost_free = systems["hybrid_no_manual_boosts"]
    assert boost_free._resolver.resolve("Birthday").category_boosts == {}
    path = _write_labels(
        tmp_path / "labels.json",
        {
            "queries": [
                {
                    "query": "Birthday",
                    "held_out": False,
                    "relevant": {"2": ["Birthday Book"]},
                }
            ],
            "expect_empty": ["xyzzy"],
        },
    )
    labels = load_evaluation_labels(path, products)
    report_path = tmp_path / "report.md"
    similarity_table = build_unknown_similarity_table(
        labels,
        resolver,
        semantic_index,
        catalog,
    )
    tuning_grid_table = build_tuning_grid(
        settings,
        catalog,
        resolver,
        semantic_index,
        labels,
    )

    report = run_evaluation(
        systems,
        labels,
        products,
        per_query=True,
        settings_used={"vector_backend": "faiss"},
        out_path=report_path,
        ablation=True,
        unknown_similarity_table=similarity_table,
        tuning_grid_table=tuning_grid_table,
    )

    assert "Hybrid per-query top 5" in capsys.readouterr().out
    assert "| hybrid_no_manual_boosts |" in report
    assert "| placeholder |" in report
    assert "| bm25 |" in report
    assert "| dense |" in report
    assert "| hybrid |" in report
    assert "Birthday Book" in report
    assert "## Unknown-query similarity" in report
    assert "| xyzzy |" in similarity_table
    assert "## Tuning grid" in report
    assert len(tuning_grid_table.splitlines()) == 26
    assert report_path.read_text(encoding="utf-8") == report
