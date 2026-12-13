"""Evaluate recommendation systems against the hand-labeled title set."""

import argparse
from itertools import product as parameter_product
import json
import logging
import os
import sys
from collections.abc import Mapping, Sequence
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np

from app.core.config import Settings
from app.schemas.occasion import OccasionEntry, OccasionProfile
from app.schemas.product import Product
from app.services.catalog import Catalog
from app.services.embeddings.embedder import SentenceTransformerEmbedder
from app.services.evaluation.labels import (
    EvaluationLabels,
    EvaluationQuery,
    load_evaluation_labels,
)
from app.services.evaluation.metrics import (
    RankingMetrics,
    empty_correct,
    evaluate_ranking,
    grouped_mean_metrics,
)
from app.services.occasion_resolver import OccasionResolver
from app.services.occasions import load_occasions
from app.services.occasion_semantic import SemanticOccasionFallback
from app.services.ranking.hybrid import HybridRecommender
from app.services.recommender.base import Recommender, ScoredProduct
from app.services.recommender.dense import DenseRecommender
from app.services.recommender.lexical import LexicalRecommender
from app.services.recommender.placeholder import PlaceholderRecommender
from app.services.search.lexical_index import LexicalIndex
from app.services.search.semantic_index import SemanticIndex

logger = logging.getLogger(__name__)
ABLATION_OVERRIDES = {
    "hybrid_no_category": {"w_category": 0.0},
    "hybrid_no_penalties": {
        "conflict_penalty": 1.0,
        "named_other_penalty": 1.0,
    },
    "hybrid_no_mmr": {
        "mmr_lambda": 0.0,
        "category_repeat_penalty": 0.0,
    },
    "hybrid_no_lexical": {"w_lex": 0.0},
    "hybrid_no_manual_boosts": {"category_boosts": "ignored"},
}
W_LEX_GRID = (0.20, 0.10, 0.05, 0.0)
MMR_LAMBDA_GRID = (0.25, 0.10)
UNKNOWN_MIN_SIMILARITY_GRID = (0.35, 0.30, 0.27)
METRIC_FIELDS = (
    ("P@5", "precision_at_5"),
    ("Recall@10", "recall_at_10"),
    ("nDCG@10", "ndcg_at_10"),
    ("MRR", "mrr"),
)


class _ManualBoostFreeResolver:
    """Delegate occasion resolution with all manual category boosts removed."""

    def __init__(self, resolver: OccasionResolver) -> None:
        """Create boost-free occasion entries and profile results."""
        self._resolver = resolver
        self._occasions = [
            occasion.model_copy(update={"category_boosts": {}})
            for occasion in resolver.occasions
        ]

    @property
    def occasions(self) -> list[OccasionEntry]:
        """Return occasion entries with empty manual category boosts."""
        return list(self._occasions)

    def resolve(self, query: str) -> OccasionProfile:
        """Resolve normally, then remove the profile's category boosts."""
        return self._resolver.resolve(query).model_copy(
            update={"category_boosts": {}}
        )


def _settings_summary(settings: Settings) -> dict[str, Any]:
    """Return safe, reproducible configuration values without credentials."""
    setting_names = (
        "embedding_model",
        "vector_backend",
        "candidate_pool",
        "dense_floor",
        "dense_ceil",
        "auto_category_cap",
        "w_dense",
        "w_lex",
        "w_category",
        "w_title",
        "conflict_penalty",
        "named_other_penalty",
        "low_quality_penalty",
        "out_of_stock_penalty",
        "unknown_min_similarity",
        "min_final_score",
        "mmr_lambda",
        "category_repeat_penalty",
    )
    return {
        **{name: getattr(settings, name) for name in setting_names},
        "pinecone_key_configured": False,
    }


def build_systems(
    catalog: Catalog,
    settings: Settings,
    resolver: OccasionResolver,
    semantic_index: SemanticIndex,
    *,
    ablation: bool = False,
) -> dict[str, Recommender]:
    """Construct comparable recommender instances with shared indexes."""
    lexical_index = LexicalIndex(catalog, settings)
    systems: dict[str, Recommender] = {
        "placeholder": PlaceholderRecommender(catalog),
        "bm25": LexicalRecommender(resolver, lexical_index, catalog),
        "dense": DenseRecommender(
            resolver,
            semantic_index,
            catalog,
            settings.dense_min_similarity,
        ),
        "hybrid": HybridRecommender(
            resolver,
            lexical_index,
            semantic_index,
            catalog,
            settings,
        ),
    }
    if not ablation:
        return systems

    for name, updates in ABLATION_OVERRIDES.items():
        if name == "hybrid_no_manual_boosts":
            resolver_without_boosts = _ManualBoostFreeResolver(resolver)
            systems[name] = HybridRecommender(
                resolver_without_boosts,
                lexical_index,
                semantic_index,
                catalog,
                settings,
                occasions=resolver_without_boosts.occasions,
            )
            continue
        systems[name] = HybridRecommender(
            resolver,
            lexical_index,
            semantic_index,
            catalog,
            settings.model_copy(update=updates),
        )
    return systems


def _evaluate_system(
    recommender: Recommender,
    labels: EvaluationLabels,
    k: int,
) -> tuple[
    dict[str, RankingMetrics],
    float,
    dict[str, list[ScoredProduct]],
]:
    """Score one recommender on labeled and expected-empty queries."""
    query_names = [query.query for query in labels.queries]
    query_names.extend(labels.expect_empty)
    results_by_query = {
        query: recommender.recommend(query, k)
        for query in query_names
    }
    held_out = {query.query: query.held_out for query in labels.queries}
    per_query: dict[str, RankingMetrics] = {}
    for query in labels.queries:
        ranked_grades = [
            _result_grade(query, result)
            for result in results_by_query[query.query]
        ]
        per_query[query.query] = evaluate_ranking(
            ranked_grades,
            query.relevant_grades,
        )
    grouped = grouped_mean_metrics(per_query, held_out)
    empty_score = empty_correct(
        [
            not results_by_query.get(query, ())
            for query in labels.expect_empty
        ]
    )
    return grouped, empty_score, results_by_query


def _result_grade(query: EvaluationQuery, result: ScoredProduct) -> int:
    """Look up relevance by product ID so duplicate titles remain separate."""
    product_id = result.product.product_id
    if product_id is None:
        return 0
    return query.grades_by_product_id.get(str(product_id), 0)


def _metric_row(
    system_name: str,
    group_metrics: Mapping[str, RankingMetrics],
    empty_score: float,
) -> list[str]:
    """Format one system's grouped metrics as a Markdown table row."""
    row = [system_name]
    for group in ("all", "known", "held_out"):
        metrics = group_metrics[group]
        row.extend(
            f"{getattr(metrics, field):.4f}"
            for _label, field in METRIC_FIELDS
        )
    row.append(f"{empty_score:.4f}")
    return row


def _render_table(
    system_results: Mapping[str, Mapping[str, Sequence[ScoredProduct]]],
    labels: EvaluationLabels,
) -> tuple[str, dict[str, dict[str, RankingMetrics]], dict[str, float]]:
    """Render the metrics table and return per-system aggregate values."""
    grouped: dict[str, dict[str, RankingMetrics]] = {}
    empty_scores: dict[str, float] = {}

    for name, results_by_query in system_results.items():
        held_out = {query.query: query.held_out for query in labels.queries}
        per_query = {
            query.query: evaluate_ranking(
                [
                    _result_grade(query, result)
                    for result in results_by_query[query.query]
                ],
                query.relevant_grades,
            )
            for query in labels.queries
        }
        grouped[name] = grouped_mean_metrics(per_query, held_out)
        empty_scores[name] = empty_correct(
            [
                not results_by_query.get(query, ())
                for query in labels.expect_empty
            ]
        )

    columns = ["System"]
    for group in ("All", "Known", "Held-out"):
        columns.extend(f"{group} {metric}" for metric, _field in METRIC_FIELDS)
    columns.append("Empty-correct")

    lines = [
        "| " + " | ".join(columns) + " |",
        "| " + " | ".join("---" for _ in columns) + " |",
    ]
    for name in system_results:
        lines.append(
            "| "
            + " | ".join(_metric_row(name, grouped[name], empty_scores[name]))
            + " |"
        )
    return "\n".join(lines), grouped, empty_scores


def _per_query_lines(
    labels: EvaluationLabels,
    hybrid_results: Mapping[str, Sequence[ScoredProduct]],
) -> list[str]:
    """Format hybrid's first five products with their title relevance grade."""
    lines: list[str] = []
    for query in labels.queries:
        lines.append(f"### {query.query}")
        results = hybrid_results.get(query.query, ())
        if not results:
            lines.append("- (no results)")
        else:
            for result in results[:5]:
                grade = _result_grade(query, result)
                lines.append(
                    f"- [{grade}] {result.product.title} "
                    f"(score={result.score:.4f})"
                )
    for query in labels.expect_empty:
        lines.append(f"### {query} (expected empty)")
        results = hybrid_results.get(query, ())
        if not results:
            lines.append("- (no results)")
        else:
            for result in results[:5]:
                lines.append(
                    f"- [0] {result.product.title} (score={result.score:.4f})"
                )
    return lines


def _markdown_cell(text: str) -> str:
    """Escape a value for a Markdown table cell."""
    return text.replace("|", r"\|").replace("\n", " ")


def build_unknown_similarity_table(
    labels: EvaluationLabels,
    resolver: OccasionResolver,
    semantic_index: SemanticIndex,
    catalog: Catalog,
) -> str:
    """Report raw dense similarities for held-out and expected-empty queries."""
    queries = [
        item.query for item in labels.queries if item.held_out
    ] + list(labels.expect_empty)
    lines = [
        "| Query | Resolved occasion | matched_by | Dense top-1 | Dense top-3 |",
        "| --- | --- | --- | --- | --- |",
    ]
    for query in queries:
        profile = resolver.resolve(query)
        if not semantic_index.available:
            unavailable = (
                f"Unavailable: {semantic_index.unavailable_reason or 'index unavailable'}"
            )
            top1 = unavailable
            top3 = unavailable
        else:
            query_vector = semantic_index.embed_query(query)
            vectors = semantic_index.get_product_embeddings()
            identifiers = semantic_index.get_product_ids()
            if len(vectors) != len(identifiers):
                raise ValueError(
                    "Semantic product IDs do not align with product embeddings"
                )
            similarities = vectors @ query_vector
            top_indices = np.argsort(-similarities, kind="stable")[:3]
            ranked_products: list[tuple[str, float]] = []
            for index in top_indices:
                identifier = identifiers[int(index)]
                product = catalog.get_by_id(identifier)
                title = product.title if product is not None else identifier
                ranked_products.append((title, float(similarities[index])))
            top1 = (
                f"{ranked_products[0][0]} ({ranked_products[0][1]:.4f})"
                if ranked_products
                else "(no products)"
            )
            top3 = "; ".join(
                f"{title} ({similarity:.4f})"
                for title, similarity in ranked_products
            ) or "(no products)"
        lines.append(
            "| "
            + " | ".join(
                (
                    _markdown_cell(query),
                    _markdown_cell(profile.name),
                    _markdown_cell(profile.matched_by),
                    _markdown_cell(top1),
                    _markdown_cell(top3),
                )
            )
            + " |"
        )
    return "\n".join(lines)


def build_tuning_grid(
    settings: Settings,
    catalog: Catalog,
    resolver: OccasionResolver,
    semantic_index: SemanticIndex,
    labels: EvaluationLabels,
    *,
    k: int = 10,
) -> str:
    """Evaluate every requested lexical/MMR/unknown-threshold combination."""
    lexical_index = LexicalIndex(catalog, settings)
    columns = [
        "W_LEX",
        "MMR_LAMBDA",
        "UNKNOWN_MIN_SIMILARITY",
        "Known P@5",
        "Known nDCG@10",
        "Known MRR",
        "Held-out P@5",
        "Held-out nDCG@10",
        "Held-out MRR",
        "Empty-correct",
    ]
    lines = [
        "| " + " | ".join(columns) + " |",
        "| " + " | ".join("---" for _ in columns) + " |",
    ]
    for w_lex, mmr_lambda, unknown_min_similarity in parameter_product(
        W_LEX_GRID,
        MMR_LAMBDA_GRID,
        UNKNOWN_MIN_SIMILARITY_GRID,
    ):
        grid_settings = settings.model_copy(
            update={
                "w_lex": w_lex,
                "mmr_lambda": mmr_lambda,
                "unknown_min_similarity": unknown_min_similarity,
            }
        )
        recommender = HybridRecommender(
            resolver,
            lexical_index,
            semantic_index,
            catalog,
            grid_settings,
        )
        groups, empty_score, _results = _evaluate_system(
            recommender,
            labels,
            k,
        )
        known = groups["known"]
        held_out = groups["held_out"]
        values = (
            f"{w_lex:.2f}",
            f"{mmr_lambda:.2f}",
            f"{unknown_min_similarity:.2f}",
            f"{known.precision_at_5:.4f}",
            f"{known.ndcg_at_10:.4f}",
            f"{known.mrr:.4f}",
            f"{held_out.precision_at_5:.4f}",
            f"{held_out.ndcg_at_10:.4f}",
            f"{held_out.mrr:.4f}",
            f"{empty_score:.4f}",
        )
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def run_evaluation(
    systems: Mapping[str, Recommender],
    labels: EvaluationLabels,
    products: Sequence[Product],
    *,
    k: int = 10,
    per_query: bool = False,
    settings_used: Mapping[str, Any] | None = None,
    out_path: str | Path | None = None,
    ablation: bool = False,
    unknown_similarity_table: str | None = None,
    tuning_grid_table: str | None = None,
    today: date | None = None,
) -> str:
    """Run all systems, print their metrics, and optionally save a report."""
    if k < 1:
        raise ValueError("k must be a positive integer")
    all_queries = [query.query for query in labels.queries]
    all_queries.extend(labels.expect_empty)
    system_results: dict[str, dict[str, list[ScoredProduct]]] = {}
    for name, recommender in systems.items():
        system_results[name] = {
            query: recommender.recommend(query, k)
            for query in all_queries
        }

    table, grouped, empty_scores = _render_table(system_results, labels)
    print(table)
    if unknown_similarity_table is not None:
        print("\nUnknown-query similarity")
        print(unknown_similarity_table)
    if tuning_grid_table is not None:
        print("\nTuning grid")
        print(tuning_grid_table)
    per_query_report: list[str] = []
    if per_query:
        if "hybrid" not in system_results:
            raise ValueError("--per-query output requires a system named 'hybrid'")
        print("\nHybrid per-query top 5 (grade: 2/1/0):")
        for line in _per_query_lines(labels, system_results["hybrid"]):
            print(line)
        per_query_report = _per_query_lines(
            labels,
            system_results["hybrid"],
        )

    evaluation_date = (today or date.today()).isoformat()
    known_count = sum(not query.held_out for query in labels.queries)
    held_out_count = sum(query.held_out for query in labels.queries)
    settings_json = json.dumps(
        dict(settings_used or {}),
        ensure_ascii=False,
        indent=2,
        sort_keys=True,
    )
    sections = [
        f"# Recommendation evaluation ({evaluation_date})",
        "",
        (
            f"Queries: {len(labels.queries)} labeled "
            f"({known_count} known, {held_out_count} held-out), "
            f"{len(labels.expect_empty)} expected-empty. "
            f"Cleaned products: {len(products)}."
        ),
        f"Ablations included: {'yes' if ablation else 'no'}.",
        "",
        "## Results",
        "",
        table,
    ]
    if unknown_similarity_table is not None:
        sections.extend(
            [
                "",
                "## Unknown-query similarity",
                "",
                unknown_similarity_table,
            ]
        )
    if tuning_grid_table is not None:
        sections.extend(["", "## Tuning grid", "", tuning_grid_table])
    sections.extend(
        [
            "",
            "## Settings used",
            "",
            "```json",
            settings_json,
            "```",
            "",
            "## Unmatched labeled titles",
            "",
        ]
    )
    if labels.unmatched_titles:
        sections.extend(f"- {title}" for title in labels.unmatched_titles)
    else:
        sections.append("None.")
    if per_query:
        sections.extend(["", "## Hybrid per-query top 5", ""])
        sections.extend(per_query_report)
    sections.extend(
        [
            "",
            "## Limitations",
            "",
            "- Small hand-labelled set.",
            "- Labels were written by the project author.",
            "- Catalog of 99 products.",
            "",
        ]
    )
    report = "\n".join(sections)
    if out_path is not None:
        destination = Path(out_path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(report, encoding="utf-8")
        print(f"Report written to {destination}")
    return report


def _build_runtime() -> tuple[Settings, Catalog, SemanticIndex, OccasionResolver]:
    """Create the shared catalog, embedder, semantic index, and resolver."""
    os.environ["VECTOR_BACKEND"] = "faiss"
    os.environ["PINECONE_API_KEY"] = ""
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    settings = Settings(
        _env_file=None,
        vector_backend="faiss",
        pinecone_api_key="",
    )
    catalog = Catalog(settings)
    embedder = SentenceTransformerEmbedder(
        settings.embedding_model,
        dimension=settings.embedding_dimension,
        batch_size=settings.embedding_batch_size,
    )
    semantic_index = SemanticIndex(
        catalog=catalog,
        embedder=embedder,
        cache_dir=settings.embedding_cache_dir,
        query_cache_size=settings.embedding_cache_size,
        vector_backend="faiss",
        pinecone_api_key="",
    )
    knowledge = load_occasions(
        settings.occasions_path,
        catalog_categories=catalog.categories(),
    )
    fallback = SemanticOccasionFallback(
        knowledge.occasions,
        embedder,
        threshold=settings.occasion_semantic_threshold,
        is_available=lambda: semantic_index.available,
    )
    resolver = OccasionResolver(
        settings.occasions_path,
        fuzzy_cutoff=settings.occasion_fuzzy_cutoff,
        catalog=catalog,
        fallback=fallback,
        knowledge=knowledge,
    )
    return settings, catalog, semantic_index, resolver


def main(argv: Sequence[str] | None = None) -> None:
    """Parse CLI options and evaluate all configured recommender variants."""
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ablation", action="store_true")
    parser.add_argument("--grid", action="store_true")
    parser.add_argument("--per-query", action="store_true")
    parser.add_argument("--k", type=int, default=10)
    parser.add_argument("--out", default="../docs/evaluation.md")
    args = parser.parse_args(argv)
    if args.k < 1:
        parser.error("--k must be a positive integer")

    logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")
    settings, catalog, semantic_index, resolver = _build_runtime()
    products = catalog.get_all()
    labels_path = Path(__file__).resolve().parents[1] / "data" / "eval" / "labels.json"
    labels = load_evaluation_labels(labels_path, products)
    systems = build_systems(
        catalog,
        settings,
        resolver,
        semantic_index,
        ablation=args.ablation,
    )
    similarity_table = build_unknown_similarity_table(
        labels,
        resolver,
        semantic_index,
        catalog,
    )
    tuning_grid_table = (
        build_tuning_grid(
            settings,
            catalog,
            resolver,
            semantic_index,
            labels,
            k=args.k,
        )
        if args.grid
        else None
    )
    settings_used = _settings_summary(settings)
    settings_used["evaluation_k"] = args.k
    settings_used["ablation_overrides"] = (
        ABLATION_OVERRIDES if args.ablation else {}
    )
    if args.grid:
        settings_used["tuning_grid"] = {
            "w_lex": W_LEX_GRID,
            "mmr_lambda": MMR_LAMBDA_GRID,
            "unknown_min_similarity": UNKNOWN_MIN_SIMILARITY_GRID,
        }
    run_evaluation(
        systems,
        labels,
        products,
        k=args.k,
        per_query=args.per_query,
        settings_used=settings_used,
        out_path=args.out,
        ablation=args.ablation,
        unknown_similarity_table=similarity_table,
        tuning_grid_table=tuning_grid_table,
    )


if __name__ == "__main__":
    main()
