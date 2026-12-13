"""Load graded title labels and map them to the cleaned product catalog."""

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.schemas.product import Product

logger = logging.getLogger(__name__)


def normalize_title(title: str) -> str:
    """Casefold a title and collapse all whitespace runs."""
    return " ".join(title.casefold().split())


@dataclass(frozen=True, slots=True)
class EvaluationQuery:
    """Graded relevance data for one labeled query."""

    query: str
    held_out: bool
    grades_by_title: dict[str, int]
    grades_by_product_id: dict[str, int]
    relevant_grades: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class EvaluationLabels:
    """Validated evaluation queries and expected-empty inputs."""

    queries: tuple[EvaluationQuery, ...]
    expect_empty: tuple[str, ...]
    unmatched_titles: tuple[str, ...]


def _read_payload(path: str | Path) -> dict[str, Any]:
    """Read the JSON labels document and reject a non-object root."""
    labels_path = Path(path)
    with labels_path.open(encoding="utf-8") as labels_file:
        payload = json.load(labels_file)
    if not isinstance(payload, dict):
        raise ValueError(f"Evaluation labels must be a JSON object: {labels_path}")
    return payload


def load_evaluation_labels(
    path: str | Path,
    products: list[Product],
) -> EvaluationLabels:
    """Map title grades to every matching cleaned product and warn on misses."""
    payload = _read_payload(path)
    products_by_title: dict[str, list[Product]] = {}
    for product in products:
        products_by_title.setdefault(normalize_title(product.title), []).append(product)

    unmatched: dict[str, str] = {}
    queries: list[EvaluationQuery] = []
    for item in payload["queries"]:
        grades_by_title: dict[str, int] = {}
        for grade_text, titles in item["relevant"].items():
            grade = int(grade_text)
            for title in titles:
                normalized = normalize_title(title)
                grades_by_title[normalized] = max(
                    grade,
                    grades_by_title.get(normalized, 0),
                )
                if normalized not in products_by_title:
                    unmatched.setdefault(normalized, title)

        grades_by_product_id = {
            str(product.product_id): grades_by_title[normalized]
            for normalized, matched_products in products_by_title.items()
            if normalized in grades_by_title
            for product in matched_products
            if product.product_id is not None
        }
        queries.append(
            EvaluationQuery(
                query=item["query"],
                held_out=bool(item.get("held_out", False)),
                grades_by_title=grades_by_title,
                grades_by_product_id=grades_by_product_id,
                relevant_grades=tuple(grades_by_product_id.values()),
            )
        )

    unmatched_titles = tuple(unmatched.values())
    if unmatched_titles:
        logger.warning(
            "Evaluation labels without a cleaned-catalog match: %s",
            "; ".join(unmatched_titles),
        )

    return EvaluationLabels(
        queries=tuple(queries),
        expect_empty=tuple(payload.get("expect_empty", [])),
        unmatched_titles=unmatched_titles,
    )
