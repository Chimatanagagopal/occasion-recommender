"""Occasion recommendation route definitions."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request

from app.schemas.recommendation import (
    RecommendationExplanation,
    RecommendationRequest,
    RecommendationResponse,
    RecommendationResult,
    UnderstoodOccasion,
)
from app.services.occasion_resolver import (
    OccasionResolver,
    get_occasion_resolver,
)
from app.services.recommender.base import (
    DebuggableRecommender,
    RecommendationSignals,
    Recommender,
    ScoredProduct,
)
from app.services.recommender.dependencies import get_recommender

router = APIRouter(prefix="/api", tags=["recommendations"])


def _rounded_signal(value: float) -> float:
    """Clamp and round one explanation signal to two decimal places."""
    return round(min(1.0, max(0.0, value)), 2)


def _explanation(
    result: ScoredProduct,
    signals: RecommendationSignals | None,
    recommender: Recommender,
    strong_threshold: float,
    good_threshold: float,
) -> RecommendationExplanation:
    """Build the public signal summary, with an available single-system signal."""
    if signals is not None:
        values = (
            signals.lexical,
            signals.dense,
            signals.category_fit,
            signals.title_match,
        )
    elif recommender.name in {"bm25", "token_overlap_placeholder"}:
        values = (result.score, 0.0, 0.0, 0.0)
    elif recommender.name == "dense":
        values = (0.0, result.score, 0.0, 0.0)
    else:
        values = (0.0, 0.0, 0.0, 0.0)

    strength = (
        "strong"
        if result.score >= strong_threshold
        else "good"
        if result.score >= good_threshold
        else "weak"
    )
    return RecommendationExplanation(
        lexical=_rounded_signal(values[0]),
        dense=_rounded_signal(values[1]),
        category_fit=_rounded_signal(values[2]),
        title_match=_rounded_signal(values[3]),
        strength=strength,
    )


@router.post("/recommend", response_model=None)
async def recommend(
    request: RecommendationRequest,
    http_request: Request,
    debug: bool = False,
    recommender: Recommender = Depends(get_recommender),
    resolver: OccasionResolver = Depends(get_occasion_resolver),
) -> RecommendationResponse | dict[str, Any]:
    """Return ranked products for a validated occasion."""
    limiter = http_request.app.state.recommendation_rate_limiter
    client_id = http_request.client.host if http_request.client else "unknown"
    if not limiter.allow_request(client_id):
        raise HTTPException(
            status_code=429,
            detail="Recommendation rate limit exceeded. Try again later.",
        )

    detailed_results = (
        recommender.recommend_with_signals(request.occasion, request.limit)
        if isinstance(recommender, DebuggableRecommender)
        else [
            (result, None)
            for result in recommender.recommend(
                request.occasion,
                request.limit,
            )
        ]
    )
    profile = resolver.resolve(request.occasion)
    settings = http_request.app.state.settings
    understood = UnderstoodOccasion(
        name=profile.name if profile.matched_by != "none" else None,
        matched_by=profile.matched_by,
        confidence=profile.confidence,
        matched_text=profile.matched_text,
        alternatives=profile.alternatives,
        known=profile.matched_by != "none",
    )
    results = [
        RecommendationResult(
            **result.model_dump(),
            explanation=_explanation(
                result,
                signals,
                recommender,
                settings.strength_strong,
                settings.strength_good,
            ),
            signals=signals if debug else None,
        )
        for result, signals in detailed_results
    ]
    response = RecommendationResponse(
        occasion=request.occasion,
        total=len(results),
        understood=understood,
        results=results,
    ).model_dump(mode="json", exclude_none=True)
    if not understood.known:
        response["understood"]["name"] = None
    return response
