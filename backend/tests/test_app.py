"""Test the FastAPI routes, validation, serialization, and middleware."""

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.schemas.occasion import OccasionProfile
from app.services.catalog import Catalog, get_catalog
from app.schemas.product import Product
from app.services.recommender.base import (
    RecommendationSignals,
    ScoredProduct,
)
from app.services.recommender.dependencies import get_recommender
from app.services.recommender.lexical import LexicalRecommender
from app.services.recommender.placeholder import PlaceholderRecommender
from app.services.occasion_resolver import (
    OccasionResolver,
    get_occasion_resolver,
)
from app.services.search.lexical_index import LexicalIndex


def _product(
    product_id: str,
    title: str,
    category_id: str,
    description: str,
    price: int,
    discount: int = 0,
) -> dict[str, Any]:
    """Build a valid catalog entry for API tests."""
    return {
        "productId": product_id,
        "categoryId": category_id,
        "name": title,
        "description": description,
        "price": price,
        "discountPercentage": discount,
        "status": "ACTIVE",
        "isApproved": True,
    }


class FailingRecommender:
    """Recommender stub that raises an error containing sensitive detail."""

    name = "failing_test_recommender"

    def recommend(self, occasion: str, limit: int) -> list[ScoredProduct]:
        """Raise an error to verify sanitized server-error responses."""
        raise RuntimeError("private internal traceback detail")


class DebuggableRecommender:
    """Stub recommender that exposes one ranking signal breakdown."""

    name = "hybrid"

    def __init__(
        self,
        product,
        score: float = 0.75,
        signals: RecommendationSignals | None = None,
    ) -> None:
        self._product = product
        self._score = score
        self._signals = signals or RecommendationSignals(
            lexical=0.5,
            dense=0.8,
            category_fit=0.6,
            title_match=1.0,
            penalties={"out_of_stock": 0.7},
            final=0.75,
        )

    def recommend(self, occasion: str, limit: int) -> list[ScoredProduct]:
        """Return the stub product through the regular response path."""
        return [
            ScoredProduct(
                product=self._product,
                score=self._score,
                reasons=["Matches: birthday"],
            )
        ][:limit]

    def recommend_with_signals(
        self,
        occasion: str,
        limit: int,
    ) -> list[tuple[ScoredProduct, RecommendationSignals]]:
        """Return a product and its debug breakdown."""
        return [
            (
                self.recommend(occasion, limit)[0],
                self._signals,
            )
        ][:limit]


class SemanticFallbackStub:
    """Return one deterministic semantic occasion for API response tests."""

    def resolve_fallback(
        self,
        normalised_query: str,
        raw_query: str,
    ) -> OccasionProfile | None:
        """Resolve only the configured fixture query."""
        if raw_query != "special occasion":
            return None
        return OccasionProfile(
            name="Wedding",
            matched_by="semantic",
            confidence=0.81,
            matched_text=normalised_query,
            description="A wedding celebration.",
            keywords=["wedding"],
            category_boosts={},
            alternatives=["Anniversary"],
        )


class SemanticIndexStub:
    """Semantic-index stub used by route tests."""

    available = False
    unavailable_reason = None
    embeddings_source = "computed"
    vector_backend = "faiss"
    vector_backend_requested = "faiss"
    vector_fallback_reason = None
    pinecone_key_configured = False
    embedder = None


def _create_client(
    directory: Path,
    rate_limit: int = 30,
    recommender: Any | None = None,
    recommender_backend: str = "placeholder",
    occasion_fallback: Any | None = None,
    settings_overrides: dict[str, Any] | None = None,
) -> TestClient:
    """Create an isolated app and catalog using temporary JSON fixtures."""
    data_directory = directory / "data"
    data_directory.mkdir()
    catalog_path = data_directory / "products.json"
    labels_path = data_directory / "category_labels.json"
    occasions_path = data_directory / "occasions.json"
    catalog_path.write_text(
        json.dumps(
            [
                _product(
                    "p1",
                    "Birthday Flower Bouquet",
                    "cat-flowers",
                    "Fresh flowers selected for birthday celebrations and gifting.",
                    100,
                    20,
                ),
                _product(
                    "p2",
                    "Wedding Chocolate Box",
                    "cat-chocolate",
                    "Premium assorted chocolates for wedding guests and celebrations.",
                    50,
                ),
                _product(
                    "p3",
                    "Anniversary Flowers",
                    "cat-flowers",
                    "A beautiful arrangement for a memorable romantic celebration.",
                    150,
                ),
            ]
        ),
        encoding="utf-8",
    )
    labels_path.write_text(
        json.dumps({"cat-flowers": "Flowers", "cat-chocolate": "Chocolates"}),
        encoding="utf-8",
    )
    occasions_path.write_text(
        json.dumps(
            {
                "version": 1,
                "generic": {
                    "name": "Gift",
                    "description": "A general gift",
                    "keywords": ["gift"],
                    "category_boosts": {},
                },
                "occasions": [
                    {
                        "name": "Birthday",
                        "featured": True,
                        "aliases": ["bday"],
                        "description": "Birthday gifts",
                        "keywords": ["birthday"],
                        "category_boosts": {},
                    },
                    {
                        "name": "Wedding",
                        "featured": True,
                        "aliases": ["marriage"],
                        "description": "Wedding gifts",
                        "keywords": ["wedding"],
                        "category_boosts": {},
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    settings = Settings(
        _env_file=None,
        catalog_path=str(catalog_path),
        category_labels_path=str(labels_path),
        occasions_path=str(occasions_path),
        recommend_rate_limit_per_minute=rate_limit,
        recommender_backend=recommender_backend,
        **(settings_overrides or {}),
    )
    catalog = Catalog(settings)
    app = create_app(settings)
    app.state.semantic_index = SemanticIndexStub()
    app.dependency_overrides[get_catalog] = lambda: catalog
    resolver = OccasionResolver(
        settings.occasions_path,
        fuzzy_cutoff=settings.occasion_fuzzy_cutoff,
        catalog=catalog,
        fallback=occasion_fallback,
    )
    app.dependency_overrides[get_occasion_resolver] = lambda: resolver
    selected_recommender = recommender
    if selected_recommender is None and recommender_backend == "bm25":
        selected_recommender = LexicalRecommender(
            resolver=resolver,
            index=LexicalIndex(catalog, settings),
            catalog=catalog,
        )
    app.dependency_overrides[get_recommender] = lambda: (
        selected_recommender or PlaceholderRecommender(catalog)
    )
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def api_client(tmp_path: Path) -> TestClient:
    """Provide an isolated API client for each test."""
    with _create_client(tmp_path) as client:
        yield client


def test_health_endpoint_and_request_id(api_client: TestClient) -> None:
    """Health response reports service metadata and includes a request ID."""
    response = api_client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "catalog_size": 3,
        "recommender_name": "token_overlap_placeholder",
        "version": "1.0.0",
        "embedding_model": "sentence-transformers/all-MiniLM-L6-v2",
        "vector_backend": "faiss",
        "semantic_available": False,
        "degraded_reason": None,
        "embeddings_source": "computed",
        "vector_backend_requested": "faiss",
        "vector_fallback_reason": None,
        "pinecone_key_configured": False,
        "hybrid_mode": "lexical_only",
        "occasion_fallback": "disabled",
    }
    assert response.headers["X-Request-ID"]


def test_frontend_dist_path_can_be_overridden(tmp_path: Path) -> None:
    """The configured frontend directory is mounted at the app root."""
    frontend_directory = tmp_path / "frontend"
    frontend_directory.mkdir()
    (frontend_directory / "index.html").write_text(
        "<!doctype html><title>Configured frontend</title>",
        encoding="utf-8",
    )

    with _create_client(
        tmp_path,
        settings_overrides={"frontend_dist_path": str(frontend_directory)},
    ) as client:
        response = client.get("/")

    assert response.status_code == 200
    assert "Configured frontend" in response.text


def test_products_paging_and_category_filter(api_client: TestClient) -> None:
    """Product listing paginates results and filters category labels."""
    page = api_client.get("/api/products?limit=1&offset=1")
    assert page.status_code == 200
    assert page.json()["total"] == 3
    assert page.json()["items"][0]["product_id"] == "p2"

    filtered = api_client.get("/api/products?category=flowers")
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 2
    assert {item["vendor_category_desc"] for item in filtered.json()["items"]} == {
        "Flowers"
    }


def test_categories_include_product_counts(api_client: TestClient) -> None:
    """Categories endpoint returns human-readable labels and kept-product counts."""
    response = api_client.get("/api/categories")
    assert response.status_code == 200
    assert response.json() == {
        "categories": [
            {"label": "Chocolates", "count": 1},
            {"label": "Flowers", "count": 2},
        ]
    }


def test_occasions_endpoint_reads_configured_file(api_client: TestClient) -> None:
    """Occasions endpoint returns its JSON-configured suggestions."""
    response = api_client.get("/api/occasions")
    assert response.status_code == 200
    assert response.json() == {"occasions": ["Birthday", "Wedding"]}


def test_recommendation_success_and_private_fields_excluded(
    api_client: TestClient,
) -> None:
    """A matching occasion returns scored products without internal fields."""
    response = api_client.post(
        "/api/recommend", json={"occasion": "  Birthday  ", "limit": 5}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["occasion"] == "Birthday"
    assert body["total"] == 1
    result = body["results"][0]
    assert result["score"] == 1.0
    assert result["reasons"] == ["birthday"]
    assert result["product"]["final_price"] == 80.0
    assert "searchable_text" not in result["product"]
    assert "low_quality" not in result["product"]


def test_bm25_api_response_fields_are_preserved_with_additions(
    tmp_path: Path,
) -> None:
    """The BM25 response preserves prior fields and adds UI metadata."""
    with _create_client(tmp_path, recommender_backend="bm25") as client:
        response = client.post(
            "/api/recommend",
            json={"occasion": "Birthday", "limit": 5},
        )

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"occasion", "total", "understood", "results"}
    assert body["occasion"] == "Birthday"
    assert body["total"] == 1
    assert body["results"][0]["product"]["product_id"] == "p1"
    assert body["results"][0]["reasons"] == ["Matched: birthday"]
    assert body["understood"] == {
        "name": "Birthday",
        "matched_by": "exact",
        "confidence": 1.0,
        "matched_text": "Birthday",
        "alternatives": [],
        "known": True,
    }
    assert body["results"][0]["explanation"] == {
        "lexical": 1.0,
        "dense": 0.0,
        "category_fit": 0.0,
        "title_match": 0.0,
        "strength": "strong",
    }


def test_debug_flag_adds_signals_and_explanations_additively(
    tmp_path: Path,
) -> None:
    """Both modes include explanations while debug signals remain unchanged."""
    catalog_client = _create_client(
        tmp_path,
        recommender=DebuggableRecommender(
            Product(product_id="p1", title="Birthday Flower Bouquet")
        ),
    )
    with catalog_client as client:
        standard = client.post(
            "/api/recommend",
            json={"occasion": "Birthday"},
        )
        detailed = client.post(
            "/api/recommend?debug=true",
            json={"occasion": "Birthday"},
        )

    assert standard.status_code == 200
    standard_result = standard.json()["results"][0]
    assert set(standard_result) == {
        "product",
        "score",
        "reasons",
        "explanation",
    }
    assert standard_result["score"] == 0.75
    assert standard_result["reasons"] == ["Matches: birthday"]
    assert standard_result["explanation"] == {
        "lexical": 0.5,
        "dense": 0.8,
        "category_fit": 0.6,
        "title_match": 1.0,
        "strength": "strong",
    }
    assert detailed.status_code == 200
    assert detailed.json()["understood"]["known"] is True
    assert detailed.json()["results"][0]["explanation"] == standard_result["explanation"]
    assert detailed.json()["results"][0]["signals"] == {
        "lexical": 0.5,
        "dense": 0.8,
        "category_fit": 0.6,
        "title_match": 1.0,
        "penalties": {"out_of_stock": 0.7},
        "final": 0.75,
    }


@pytest.mark.parametrize(
    ("query", "matched_by", "name"),
    [
        ("bday", "alias", "Birthday"),
        ("Birthdy", "fuzzy", "Birthday"),
        ("special occasion", "semantic", "Wedding"),
        ("nonsense query", "none", None),
    ],
)
def test_understood_occassion_metadata_for_all_resolution_modes(
    tmp_path: Path,
    query: str,
    matched_by: str,
    name: str | None,
) -> None:
    """The response exposes the resolver outcome including unknown queries."""
    with _create_client(
        tmp_path,
        occasion_fallback=SemanticFallbackStub(),
    ) as client:
        response = client.post(
            "/api/recommend",
            json={"occasion": query},
        )

    assert response.status_code == 200
    understood = response.json()["understood"]
    assert understood["matched_by"] == matched_by
    assert understood["name"] == name
    assert understood["known"] is (matched_by != "none")
    assert isinstance(understood["confidence"], float)
    assert isinstance(understood["matched_text"], str)
    assert isinstance(understood["alternatives"], list)


@pytest.mark.parametrize(
    ("score", "expected_strength"),
    [(0.60, "strong"), (0.40, "good"), (0.39, "weak")],
)
def test_explanation_rounding_and_configured_strength_thresholds(
    tmp_path: Path,
    score: float,
    expected_strength: str,
) -> None:
    """Signals are rounded and strength bands use configured threshold values."""
    recommender = DebuggableRecommender(
        Product(product_id="p1", title="Birthday Flower Bouquet"),
        score=score,
        signals=RecommendationSignals(
            lexical=0.506,
            dense=0.804,
            category_fit=0.256,
            title_match=1.0,
            penalties={},
            final=score,
        ),
    )
    with _create_client(
        tmp_path,
        recommender=recommender,
        settings_overrides={
            "strength_strong": 0.60,
            "strength_good": 0.40,
        },
    ) as client:
        response = client.post(
            "/api/recommend",
            json={"occasion": "Birthday"},
        )

    explanation = response.json()["results"][0]["explanation"]
    assert explanation == {
        "lexical": 0.51,
        "dense": 0.8,
        "category_fit": 0.26,
        "title_match": 1.0,
        "strength": expected_strength,
    }
    for key in ("lexical", "dense", "category_fit", "title_match"):
        assert 0.0 <= explanation[key] <= 1.0
        assert len(str(explanation[key]).partition(".")[2]) <= 2


def test_recommendation_empty_result_is_success(api_client: TestClient) -> None:
    """An occasion with no token matches returns an empty 200 response."""
    response = api_client.post(
        "/api/recommend", json={"occasion": "zz", "limit": 12}
    )
    assert response.status_code == 200
    assert response.json() == {
        "occasion": "zz",
        "total": 0,
        "understood": {
            "name": None,
            "matched_by": "none",
            "confidence": 0.0,
            "matched_text": "zz",
            "alternatives": [],
            "known": False,
        },
        "results": [],
    }


@pytest.mark.parametrize(
    "occasion",
    ["x", "x" * 101, 42],
)
def test_recommendation_validation_errors_use_shared_shape(
    api_client: TestClient, occasion: Any
) -> None:
    """Short, long, and wrong-typed occasions return the shared 422 shape."""
    response = api_client.post("/api/recommend", json={"occasion": occasion})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert set(response.json()) == {"error"}
    assert set(response.json()["error"]) == {"code", "message"}


def test_recommendation_rate_limit_returns_429(tmp_path: Path) -> None:
    """Requests over the configured per-IP limit use the shared error shape."""
    with _create_client(tmp_path, rate_limit=1) as client:
        payload = {"occasion": "Birthday"}
        assert client.post("/api/recommend", json=payload).status_code == 200
        response = client.post("/api/recommend", json=payload)

    assert response.status_code == 429
    assert response.json()["error"]["code"] == "rate_limit_exceeded"


def test_product_serialization_excludes_internal_fields(
    api_client: TestClient,
) -> None:
    """Product API responses omit internal search and quality fields."""
    response = api_client.get("/api/products")
    assert response.status_code == 200
    item = response.json()["items"][0]
    assert "searchable_text" not in item
    assert "low_quality" not in item
    assert item["final_price"] == 80.0


def test_not_found_error_uses_shared_shape(api_client: TestClient) -> None:
    """Unknown routes return a clean not-found error."""
    response = api_client.get("/api/not-a-route")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_unexpected_error_does_not_leak_details(tmp_path: Path) -> None:
    """Unexpected failures return a generic message without exception detail."""
    with _create_client(tmp_path, recommender=FailingRecommender()) as client:
        response = client.post(
            "/api/recommend", json={"occasion": "Birthday"}
        )

    assert response.status_code == 500
    assert response.json() == {
        "error": {
            "code": "internal_server_error",
            "message": "An unexpected error occurred.",
        }
    }
    assert "private internal traceback detail" not in response.text
