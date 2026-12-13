"""Pure ranking metrics for graded recommendation results."""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RankingMetrics:
    """Standard ranking metrics for one query."""

    precision_at_5: float
    recall_at_10: float
    ndcg_at_10: float
    mrr: float


def precision_at_5(ranked_grades: Sequence[int]) -> float:
    """Return fixed-denominator precision at rank five."""
    return sum(grade >= 1 for grade in ranked_grades[:5]) / 5


def recall_at_10(
    ranked_grades: Sequence[int],
    relevant_grades: Sequence[int],
) -> float:
    """Return recall among the first ten products."""
    relevant_count = sum(grade >= 1 for grade in relevant_grades)
    if relevant_count == 0:
        return 0.0
    retrieved_count = sum(grade >= 1 for grade in ranked_grades[:10])
    return retrieved_count / relevant_count


def dcg_at_10(ranked_grades: Sequence[int]) -> float:
    """Compute DCG using the supplied grade as gain and log2 discount."""
    return sum(
        grade / math.log2(rank + 1)
        for rank, grade in enumerate(ranked_grades[:10], start=1)
        if grade > 0
    )


def ndcg_at_10(
    ranked_grades: Sequence[int],
    relevant_grades: Sequence[int],
) -> float:
    """Return nDCG with graded gains and an ideal ranking of all labels."""
    ideal_dcg = dcg_at_10(sorted(relevant_grades, reverse=True))
    if ideal_dcg == 0.0:
        return 0.0
    return dcg_at_10(ranked_grades) / ideal_dcg


def mean_reciprocal_rank(ranked_grades: Sequence[int]) -> float:
    """Return the reciprocal rank of the first relevant result, or zero."""
    for rank, grade in enumerate(ranked_grades[:10], start=1):
        if grade >= 1:
            return 1.0 / rank
    return 0.0


def evaluate_ranking(
    ranked_grades: Sequence[int],
    relevant_grades: Sequence[int],
) -> RankingMetrics:
    """Calculate all requested metrics for one ranked query."""
    return RankingMetrics(
        precision_at_5=precision_at_5(ranked_grades),
        recall_at_10=recall_at_10(ranked_grades, relevant_grades),
        ndcg_at_10=ndcg_at_10(ranked_grades, relevant_grades),
        mrr=mean_reciprocal_rank(ranked_grades),
    )


def mean_metrics(metrics: Sequence[RankingMetrics]) -> RankingMetrics:
    """Return the arithmetic mean of per-query metrics."""
    if not metrics:
        return RankingMetrics(0.0, 0.0, 0.0, 0.0)
    count = len(metrics)
    return RankingMetrics(
        precision_at_5=sum(item.precision_at_5 for item in metrics) / count,
        recall_at_10=sum(item.recall_at_10 for item in metrics) / count,
        ndcg_at_10=sum(item.ndcg_at_10 for item in metrics) / count,
        mrr=sum(item.mrr for item in metrics) / count,
    )


def grouped_mean_metrics(
    metrics_by_query: Mapping[str, RankingMetrics],
    held_out_by_query: Mapping[str, bool],
) -> dict[str, RankingMetrics]:
    """Average labeled-query metrics across all, known, and held-out groups."""
    return {
        "all": mean_metrics(list(metrics_by_query.values())),
        "known": mean_metrics(
            [
                metrics
                for query, metrics in metrics_by_query.items()
                if not held_out_by_query[query]
            ]
        ),
        "held_out": mean_metrics(
            [
                metrics
                for query, metrics in metrics_by_query.items()
                if held_out_by_query[query]
            ]
        ),
    }


def empty_correct(empty_flags: Sequence[bool]) -> float:
    """Return the fraction of expected-empty queries with no results."""
    if not empty_flags:
        return 0.0
    return sum(empty_flags) / len(empty_flags)
