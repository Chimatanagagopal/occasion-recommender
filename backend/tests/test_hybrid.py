"""Tests for hybrid recommendation ranking, penalties, and diversity."""

import json
import re
from pathlib import Path
from typing import Any

import numpy as np

from app.core.config import Settings
from app.schemas.occasion import OccasionEntry, OccasionProfile
from app.schemas.product import Product
from app.services.catalog import Catalog
from app.services.occasions import load_occasions
from app.services.recommender.base import RecommendationSignals
from app.services.ranking.hybrid import HybridRecommender, _Candidate
from app.services.search.lexical_index import LexicalIndex
from app.services.search.semantic_index import SemanticHit
from app.utils.text import tokenize


class ResolverStub:
    """Resolve all fixture queries to one supplied occasion profile."""

    def __init__(
        self,
        profile: OccasionProfile,
        occasions: list[OccasionEntry],
    ) -> None:
        self._profile = profile
        self.occasions = occasions

    def resolve(self, _query: str) -> OccasionProfile:
        """Return the configured fixture profile."""
        return self._profile


class SemanticIndexStub:
    """Controlled in-memory semantic index with no model or network access."""

    def __init__(
        self,
        catalog: Catalog,
        vectors: dict[str, list[float]],
        query_vector: list[float],
        available: bool = True,
    ) -> None:
        self.available = available
        self._ids = [str(product.product_id) for product in catalog.get_all()]
        self._vectors = np.asarray(
            [vectors[identifier] for identifier in self._ids],
            dtype=np.float32,
        )
        self._query = np.asarray(query_vector, dtype=np.float32)
        self._centroids: dict[str, np.ndarray] = {}
        categories: dict[str, list[np.ndarray]] = {}
        for product, vector in zip(catalog.get_all(), self._vectors):
            categories.setdefault(
                product.vendor_category_desc or "General",
                [],
            ).append(vector)
        for category, rows in categories.items():
            centroid = np.mean(rows, axis=0)
            norm = np.linalg.norm(centroid)
            self._centroids[category] = centroid / norm if norm else centroid

    def embed_query(self, _text: str) -> np.ndarray:
        """Return a deterministic query vector."""
        return self._query.copy()

    def get_product_embeddings(self) -> np.ndarray:
        """Return fixture product embeddings."""
        return self._vectors.copy()

    def get_product_ids(self) -> list[str]:
        """Return fixture identifiers in vector order."""
        return list(self._ids)

    def get_category_centroids(self) -> dict[str, np.ndarray]:
        """Return fixture category centroids."""
        return dict(self._centroids)

    def search(self, _text: str, top_k: int) -> list[SemanticHit]:
        """Return nearest fixture vectors by cosine similarity."""
        query = self._query / np.linalg.norm(self._query)
        vectors = self._vectors / np.linalg.norm(
            self._vectors,
            axis=1,
            keepdims=True,
        )
        scores = vectors @ query
        ranked = sorted(
            zip(self._ids, scores),
            key=lambda item: (-float(item[1]), item[0]),
        )
        return [
            SemanticHit(product_id=identifier, similarity=float(score))
            for identifier, score in ranked[:top_k]
        ]


def _profile(
    name: str = "Birthday",
    matched_by: str = "exact",
    category_boosts: dict[str, float] | None = None,
    related: list[str] | None = None,
) -> OccasionProfile:
    """Build a resolved profile with controlled lexical text."""
    return OccasionProfile(
        name=name,
        matched_by=matched_by,
        confidence=1.0 if matched_by != "none" else 0.0,
        matched_text=name,
        description=f"{name} occasion for personal celebrations",
        keywords=[name.casefold(), "celebration", "thoughtful"],
        category_boosts=category_boosts or {},
        exclusive=name in {"Diwali", "Holi", "Christmas"},
        related=related or [],
    )


def _write_catalog(
    tmp_path: Path,
    products: list[dict[str, Any]],
    categories: dict[str, str],
) -> tuple[Catalog, Settings]:
    """Write valid catalog fixtures and load them through production cleaning."""
    tmp_path.mkdir(parents=True, exist_ok=True)
    catalog_path = tmp_path / "products.json"
    labels_path = tmp_path / "labels.json"
    catalog_path.write_text(json.dumps(products), encoding="utf-8")
    labels_path.write_text(json.dumps(categories), encoding="utf-8")
    settings = Settings(
        _env_file=None,
        catalog_path=str(catalog_path),
        category_labels_path=str(labels_path),
        min_final_score=0.0,
    )
    return Catalog(settings), settings


def _payload(
    identifier: str,
    title: str,
    category_id: str = "cat",
    stock: int | None = 5,
) -> dict[str, Any]:
    """Create one product that passes all catalog-cleaning rules."""
    return {
        "id": identifier,
        "categoryId": category_id,
        "name": title,
        "description": "A carefully crafted item with durable materials.",
        "price": 25,
        "stock": stock,
        "status": "ACTIVE",
        "isApproved": True,
    }


def _hybrid(
    tmp_path: Path,
    products: list[dict[str, Any]],
    category_labels: dict[str, str],
    profile: OccasionProfile,
    vectors: dict[str, list[float]],
    query_vector: list[float] | None = None,
    occasions: list[OccasionEntry] | None = None,
    settings_overrides: dict[str, Any] | None = None,
    semantic_available: bool = True,
) -> tuple[HybridRecommender, Catalog, Settings]:
    """Build a complete hybrid recommender backed only by local fakes."""
    catalog, base_settings = _write_catalog(
        tmp_path,
        products,
        category_labels,
    )
    settings = base_settings.model_copy(
        update=settings_overrides or {},
    )
    return (
        HybridRecommender(
            resolver=ResolverStub(profile, occasions or []),  # type: ignore[arg-type]
            lexical_index=LexicalIndex(catalog, settings),
            semantic_index=SemanticIndexStub(
                catalog,
                vectors,
                query_vector or [1.0, 0.0],
                available=semantic_available,
            ),
            catalog=catalog,
            settings=settings,
        ),
        catalog,
        settings,
    )


def test_exclusive_occasions_load_from_knowledge_file() -> None:
    """Only the six specified festival and holiday occasions are exclusive."""
    path = Path(__file__).resolve().parents[1] / "data" / "occasions.json"
    knowledge = load_occasions(path)
    exclusive = {entry.name for entry in knowledge.occasions if entry.exclusive}

    assert exclusive == {
        "Diwali",
        "Holi",
        "Christmas",
        "Raksha Bandhan",
        "Valentine's Day",
        "Mother's Day",
    }
    assert all(not entry.exclusive for entry in knowledge.occasions if entry.name == "Wedding")
    by_name = {entry.name: entry for entry in knowledge.occasions}
    assert by_name["Retirement"].category_boosts["Milestone Gifts"] == 0.3
    assert by_name["Graduation"].category_boosts["Milestone Gifts"] == 0.3
    assert by_name["Farewell"].category_boosts["Milestone Gifts"] == 0.3
    assert by_name["Anniversary"].category_boosts["Milestone Gifts"] == 0.4
    assert by_name["Wedding"].related == [
        "Engagement",
        "Anniversary",
        "Valentine's Day",
    ]


def test_conflicting_festival_titles_are_penalized_only_for_other_festivals(
    tmp_path: Path,
) -> None:
    """Holi products lose score for Diwali but retain their score for Holi."""
    entries = [
        OccasionEntry(
            name=name,
            description=f"Festival occasion for {name}",
            exclusive=True,
        )
        for name in ("Diwali", "Holi")
    ]
    products = [
        _payload("diwali", "Diwali Dry Fruits Hamper"),
        _payload("holi", "Holi Dry Fruits Hamper"),
    ]
    vectors = {"diwali": [1.0, 0.0], "holi": [1.0, 0.0]}
    settings = {
        "w_dense": 0.5,
        "w_lex": 0.0,
        "w_category": 0.0,
        "w_title": 0.5,
        "min_final_score": 0.0,
    }
    diwali, _, _ = _hybrid(
        tmp_path / "diwali",
        products,
        {"cat": "Festive Hampers"},
        _profile("Diwali"),
        vectors,
        occasions=entries,
        settings_overrides=settings,
    )
    holi, _, _ = _hybrid(
        tmp_path / "holi",
        products,
        {"cat": "Festive Hampers"},
        _profile("Holi"),
        vectors,
        occasions=entries,
        settings_overrides=settings,
    )

    diwali_details = dict(
        (str(result.product.product_id), signals)
        for result, signals in diwali.recommend_with_signals("Diwali", 5)
    )
    holi_results = {
        str(result.product.product_id): (result, signals)
        for result, signals in holi.recommend_with_signals("Holi", 5)
    }

    assert diwali_details["holi"].penalties["conflict"] == 0.35
    assert "conflict" not in holi_results["holi"][1].penalties
    assert diwali_details["holi"].final < holi_results["holi"][0].score


def test_nonexclusive_engagement_title_is_not_penalized_for_wedding(
    tmp_path: Path,
) -> None:
    """An Engagement product is not a conflicting exclusive occasion."""
    recommender, _, _ = _hybrid(
        tmp_path,
        [_payload("engagement", "Engagement Gift")],
        {"cat": "Milestone Gifts"},
        _profile(
            "Wedding",
            related=["Engagement", "Anniversary", "Valentine's Day"],
        ),
        {"engagement": [1.0, 0.0]},
        occasions=[
            OccasionEntry(
                name="Diwali",
                description="Festival occasion",
                exclusive=True,
            ),
            OccasionEntry(
                name="Engagement",
                description="Occasion information",
            ),
        ],
    )

    details = recommender.recommend_with_signals("Wedding", 1)

    assert details
    assert "conflict" not in details[0][1].penalties


def test_named_other_penalty_for_birthday_and_retirement_but_not_wedding(
    tmp_path: Path,
) -> None:
    """Unrelated occasion names are demoted while Wedding's related Engagement stays."""
    titles = [
        ("engagement", "Engagement Gift"),
        ("housewarming", "Housewarming Gifts"),
        ("baby-shower", "Baby Shower & Newborn Gifts"),
    ]
    products = [_payload(identifier, title) for identifier, title in titles]
    vectors = {identifier: [1.0, 0.0] for identifier, _title in titles}
    entries = [
        OccasionEntry(
            name=name,
            description=f"Occasion information for {name}",
            exclusive=name == "Valentine's Day",
        )
        for name in (
            "Birthday",
            "Retirement",
            "Wedding",
            "Engagement",
            "Housewarming",
            "Baby Shower",
            "Anniversary",
            "Valentine's Day",
        )
    ]
    birthday, _, _ = _hybrid(
        tmp_path / "birthday",
        products,
        {"cat": "Milestone Gifts"},
        _profile("Birthday"),
        vectors,
        occasions=entries,
        settings_overrides={"min_final_score": 0.0},
    )
    retirement, _, _ = _hybrid(
        tmp_path / "retirement",
        products,
        {"cat": "Milestone Gifts"},
        _profile("Retirement"),
        vectors,
        occasions=entries,
        settings_overrides={"min_final_score": 0.0},
    )
    wedding, _, _ = _hybrid(
        tmp_path / "wedding",
        products,
        {"cat": "Milestone Gifts"},
        _profile(
            "Wedding",
            related=["Engagement", "Anniversary", "Valentine's Day"],
        ),
        vectors,
        occasions=entries,
        settings_overrides={"min_final_score": 0.0},
    )

    def signal_map(
        recommender: HybridRecommender,
        query: str,
    ) -> dict[str, RecommendationSignals]:
        return {
            str(result.product.product_id): signals
            for result, signals in recommender.recommend_with_signals(query, 5)
        }

    birthday_signals = signal_map(birthday, "Birthday")
    retirement_signals = signal_map(retirement, "Retirement")
    wedding_signals = signal_map(wedding, "Wedding")

    for identifier, _title in titles:
        assert birthday_signals[identifier].penalties["named_other"] == 0.6
        assert retirement_signals[identifier].penalties["named_other"] == 0.6
    assert "named_other" not in wedding_signals["engagement"].penalties


def test_manual_category_boost_surfaces_jewellery_product(tmp_path: Path) -> None:
    """A strong manual category boost admits and ranks a lexical/dense miss."""
    recommender, _, _ = _hybrid(
        tmp_path,
        [_payload("earrings", "Gold Earrings", "jewellery")],
        {"jewellery": "Jewellery"},
        _profile("Wedding", category_boosts={"Jewellery": 1.0}),
        {"earrings": [0.0, 1.0]},
        query_vector=[1.0, 0.0],
        settings_overrides={
            "w_dense": 0.0,
            "w_lex": 0.0,
            "w_category": 1.0,
            "w_title": 0.0,
            "dense_floor": 0.9,
            "dense_ceil": 1.0,
        },
    )

    results = recommender.recommend_with_signals("Wedding", 5)

    assert results[0][0].product.product_id == "earrings"
    assert results[0][1].category_fit == 1.0
    assert results[0][0].reasons[0] == "Fits Wedding: Jewellery category"


def test_auto_category_fit_scores_category_without_manual_boost(
    tmp_path: Path,
) -> None:
    """A category centroid supplies a useful fit when manual boosts are empty."""
    recommender, _, _ = _hybrid(
        tmp_path,
        [
            _payload("jewellery", "Gold Earrings", "jewellery"),
            _payload("flowers", "Rose Bouquet", "flowers"),
        ],
        {"jewellery": "Jewellery", "flowers": "Flowers"},
        _profile("Wedding"),
        {"jewellery": [1.0, 0.0], "flowers": [0.0, 1.0]},
        query_vector=[1.0, 0.0],
        settings_overrides={
            "w_dense": 0.0,
            "w_lex": 0.0,
            "w_category": 1.0,
            "w_title": 0.0,
        },
    )

    results = recommender.recommend_with_signals("Wedding", 5)

    assert results[0][0].product.product_id == "jewellery"
    assert results[0][1].category_fit == 0.6


def test_unknown_query_below_dense_threshold_returns_no_results(
    tmp_path: Path,
) -> None:
    """Unknown text cannot return lexical-only results below its dense gate."""
    recommender, _, _ = _hybrid(
        tmp_path,
        [_payload("item", "A useful product")],
        {"cat": "Useful Items"},
        _profile("Gift", matched_by="none"),
        {"item": [0.2, float(np.sqrt(0.96))]},
        query_vector=[1.0, 0.0],
    )

    assert recommender.recommend("xyzzy", 5) == []


def test_mmr_selects_a_distinct_embedding_after_top_result(
    tmp_path: Path,
) -> None:
    """MMR can prefer a less similar item over a near-duplicate."""
    recommender, _, _ = _hybrid(
        tmp_path,
        [
            _payload("a", "Birthday Item A"),
            _payload("b", "Birthday Item B"),
            _payload("c", "Birthday Item C"),
        ],
        {"cat": "Products"},
        _profile(),
        {
            "a": [1.0, 0.0],
            "b": [0.999, 0.045],
            "c": [0.8, 0.6],
        },
        settings_overrides={"mmr_lambda": 0.5},
    )
    product_a = Product(product_id="a", title="A")
    product_b = Product(product_id="b", title="B")
    product_c = Product(product_id="c", title="C")
    candidates = [
        _Candidate(product_a, np.array([1.0, 0.0]), 0, 0, 0, 0, {}, 0.9),
        _Candidate(product_b, np.array([0.999, 0.045]), 0, 0, 0, 0, {}, 0.85),
        _Candidate(product_c, np.array([0.8, 0.6]), 0, 0, 0, 0, {}, 0.8),
    ]

    selected = recommender._select_mmr(candidates, 2)

    assert [candidate.product.product_id for candidate in selected] == ["a", "c"]


def test_mmr_category_repeat_penalty_reduces_same_category_run(
    tmp_path: Path,
) -> None:
    """The repeat penalty selects a lower-ranked item from another category."""
    recommender, _, _ = _hybrid(
        tmp_path,
        [
            _payload("a", "Birthday Item A", "one"),
            _payload("b", "Birthday Item B", "one"),
            _payload("c", "Birthday Item C", "two"),
        ],
        {"one": "Category One", "two": "Category Two"},
        _profile(),
        {
            "a": [1.0, 0.0],
            "b": [1.0, 0.0],
            "c": [1.0, 0.0],
        },
        settings_overrides={
            "mmr_lambda": 0.25,
            "category_repeat_penalty": 0.08,
        },
    )
    candidates = [
        _Candidate(
            Product(
                product_id="a",
                title="A",
                vendor_category_desc="Category One",
            ),
            np.array([1.0, 0.0]),
            0,
            0,
            0,
            0,
            {},
            0.9,
        ),
        _Candidate(
            Product(
                product_id="b",
                title="B",
                vendor_category_desc="Category One",
            ),
            np.array([1.0, 0.0]),
            0,
            0,
            0,
            0,
            {},
            0.85,
        ),
        _Candidate(
            Product(
                product_id="c",
                title="C",
                vendor_category_desc="Category Two",
            ),
            np.array([1.0, 0.0]),
            0,
            0,
            0,
            0,
            {},
            0.8,
        ),
    ]

    selected = recommender._select_mmr(candidates, 2)

    assert [candidate.product.product_id for candidate in selected] == ["a", "c"]


def test_quality_and_stock_penalties_are_multiplicative(tmp_path: Path) -> None:
    """Low quality and zero stock apply their configured factors to final score."""
    recommender, catalog, _ = _hybrid(
        tmp_path,
        [_payload("item", "Birthday Product", stock=0)],
        {"cat": "Products"},
        _profile(),
        {"item": [1.0, 0.0]},
        settings_overrides={
            "w_dense": 0.0,
            "w_lex": 0.0,
            "w_category": 0.0,
            "w_title": 1.0,
        },
    )
    product = catalog.get_by_id("item")
    assert product is not None
    product.low_quality = True

    results = recommender.recommend_with_signals("Birthday", 1)

    assert results
    result, signals = results[0]
    assert signals.penalties == {"low_quality": 0.9, "out_of_stock": 0.7}
    assert result.score == 0.63


def test_reasons_keep_full_category_and_filter_generic_match_terms(
    tmp_path: Path,
) -> None:
    """Category labels remain intact while generic query terms are omitted."""
    recommender, _, _ = _hybrid(
        tmp_path,
        [_payload("item", "Birthday Gift Basket")],
        {"cat": "Curated Gifts"},
        _profile("Birthday", category_boosts={"Curated Gifts": 0.8}),
        {"item": [1.0, 0.0]},
    )

    results = recommender.recommend("Birthday", 1)

    assert results
    reasons = " ".join(results[0].reasons).casefold()
    assert "fits birthday: curated gifts category" in reasons
    for stopword in (
        "between", "within", "into", "over", "under", "during", "about",
        "new", "also", "just", "very", "there", "their", "them", "they",
    ):
        assert re.search(rf"(?<!\w){stopword}(?!\w)", reasons) is None
    for reason in results[0].reasons:
        if reason.startswith("Matches:"):
            for term in recommender._settings.generic_terms:
                assert re.search(
                    rf"(?<!\w){re.escape(term)}(?!\w)",
                    reason.casefold(),
                ) is None
            assert set(tokenize(reason.partition(":")[2])).isdisjoint(
                {
                    "the", "and", "for", "with", "our", "your", "of", "in",
                    "to", "a", "an", "is", "are", "this", "that", "it",
                    "each", "every", "or", "as", "at", "be", "we", "you",
                    "can", "will", "all", "from", "so", "if", "no", "not",
                    "but", "more", "any", "has", "have", "was", "were",
                }
            )


def test_title_match_requires_full_occasion_or_long_alias_phrase(
    tmp_path: Path,
) -> None:
    """Multiword occasion titles need the whole phrase; aliases may also match."""
    office_entry = OccasionEntry(
        name="Office Party",
        aliases=["work bash"],
        description="A work celebration.",
    )
    office_recommender, _, _ = _hybrid(
        tmp_path / "office",
        [
            _payload("wears", "Office wears"),
            _payload("occasion", "Office Party Welcome Kit"),
            _payload("alias", "Work Bash Welcome Kit"),
        ],
        {"cat": "Products"},
        _profile("Office Party"),
        {
            "wears": [1.0, 0.0],
            "occasion": [0.0, 1.0],
            "alias": [-1.0, 0.0],
        },
        occasions=[office_entry],
        settings_overrides={
            "w_dense": 0.0,
            "w_lex": 0.0,
            "w_category": 0.0,
            "w_title": 1.0,
        },
    )
    office_results = {
        result.product.product_id: (result, signals)
        for result, signals in office_recommender.recommend_with_signals(
            "Office Party",
            10,
        )
    }

    assert office_results["wears"][1].title_match == 0.0
    assert not any(
        reason.startswith("Named for")
        for reason in office_results["wears"][0].reasons
    )
    assert office_results["occasion"][1].title_match == 1.0
    assert office_results["alias"][1].title_match == 1.0

    diwali_recommender, _, _ = _hybrid(
        tmp_path / "diwali",
        [_payload("diwali", "Diwali Dry fruits hampers")],
        {"cat": "Products"},
        _profile("Diwali"),
        {"diwali": [1.0, 0.0]},
        occasions=[
            OccasionEntry(
                name="Diwali",
                description="A festival of lights.",
            )
        ],
        settings_overrides={
            "w_dense": 0.0,
            "w_lex": 0.0,
            "w_category": 0.0,
            "w_title": 1.0,
        },
    )
    diwali_results = diwali_recommender.recommend_with_signals("Diwali", 1)

    assert diwali_results[0][1].title_match == 1.0
    assert "Named for Diwali" in diwali_results[0][0].reasons


def test_celebration_inflections_are_filtered_as_generic(tmp_path: Path) -> None:
    """Celebrating, celebrated, and celebration are one generic term family."""
    recommender, _, _ = _hybrid(
        tmp_path,
        [_payload("item", "Celebrating celebrated celebration basket")],
        {"cat": "Products"},
        _profile(),
        {"item": [1.0, 0.0]},
    )
    candidate = _Candidate(
        Product(
            product_id="item",
            title="Celebrating celebrated celebration basket",
        ),
        None,
        0.0,
        0.0,
        0.0,
        0.0,
        {},
        0.3,
    )

    reasons = recommender._reasons(
        candidate,
        _profile(),
        "Birthday",
        ["celebrating", "celebrated", "celebration"],
    )

    assert reasons == ["Loosely related to Birthday"]


def test_new_reason_stopwords_are_removed_from_search_terms(
    tmp_path: Path,
) -> None:
    """New stopwords cannot appear in match terms or occasion-name reasons."""
    assert tokenize(
        "between within into over under during about new also just very "
        "there their them they"
    ) == []
    recommender, _, _ = _hybrid(
        tmp_path,
        [_payload("item", "Useful Product")],
        {"cat": "Useful Items"},
        _profile("Gift", matched_by="none"),
        {"item": [1.0, 0.0]},
    )

    results = recommender.recommend("xyzzy during", 1)

    assert results
    assert not re.search(r"(?<!\w)during(?!\w)", " ".join(results[0].reasons))


def test_degraded_mode_uses_lexical_and_manual_signals_only(
    tmp_path: Path,
) -> None:
    """An unavailable semantic index falls back to normalized lexical scoring."""
    recommender, _, _ = _hybrid(
        tmp_path,
        [
            _payload("birthday", "Birthday Journal", "stationery"),
            _payload("other", "Wooden Serving Tray", "home"),
            _payload("third", "Ceramic Plant Pot", "decor"),
        ],
        {
            "stationery": "Stationery",
            "home": "Home Decor",
            "decor": "Home Decor",
        },
        _profile("Birthday", category_boosts={"Stationery": 0.7}),
        {
            "birthday": [1.0, 0.0],
            "other": [0.0, 1.0],
            "third": [-1.0, 0.0],
        },
        semantic_available=False,
    )

    results = recommender.recommend_with_signals("Birthday", 1)

    assert results
    signals = results[0][1]
    assert signals.dense == 0.0
    assert signals.lexical > 0.0
    assert abs(
        recommender._normalized_weights(False)["lexical"]
        + recommender._normalized_weights(False)["category"]
        + recommender._normalized_weights(False)["title"]
        - 1.0
    ) < 1e-8


def test_weights_normalize_in_full_and_degraded_modes(tmp_path: Path) -> None:
    """Configured fusion weights are normalized over their active signals."""
    recommender, _, _ = _hybrid(
        tmp_path,
        [_payload("item", "Birthday Product")],
        {"cat": "Products"},
        _profile(),
        {"item": [1.0, 0.0]},
        settings_overrides={
            "w_dense": 3.0,
            "w_lex": 2.0,
            "w_category": 1.0,
            "w_title": 2.0,
        },
    )

    full = recommender._normalized_weights(True)
    lexical_only = recommender._normalized_weights(False)

    assert abs(sum(full.values()) - 1.0) < 1e-8
    assert abs(sum(lexical_only.values()) - 1.0) < 1e-8
    assert lexical_only["dense"] == 0.0


def test_default_recommender_backend_is_hybrid() -> None:
    """Hybrid and tuned ranking weights are defaults; legacy backends remain valid."""
    settings = Settings(_env_file=None)
    assert settings.recommender_backend == "hybrid"
    assert settings.w_lex == 0.05
    assert settings.mmr_lambda == 0.10
    assert settings.unknown_min_similarity == 0.35
    for backend in ("placeholder", "bm25", "dense", "hybrid"):
        assert Settings(_env_file=None, recommender_backend=backend)
