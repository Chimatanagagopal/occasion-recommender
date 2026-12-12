"""BM25 lexical index built once from the catalog."""

import logging
from functools import lru_cache
from time import perf_counter

from pydantic import BaseModel, Field
from rank_bm25 import BM25Okapi

from app.core.config import Settings, get_settings
from app.services.catalog import Catalog, get_catalog
from app.services.search.documents import build_document

logger = logging.getLogger(__name__)


class LexicalHit(BaseModel):
    """A normalized BM25 hit with the query terms found in the document."""

    product_id: str
    raw_score: float
    score: float = Field(ge=0.0, le=1.0)
    matched_terms: list[str]


class LexicalIndex:
    """BM25 index over catalog product documents."""

    def __init__(
        self,
        catalog: Catalog,
        settings: Settings,
    ) -> None:
        """Build the lexical index once and retain its product mapping."""
        started_at = perf_counter()
        self._documents = [
            build_document(product, settings)
            for product in catalog.get_all()
        ]
        self._document_by_id = {
            document.product_id: document for document in self._documents
        }
        corpus = [document.tokens for document in self._documents]
        self._bm25 = BM25Okapi(corpus, k1=settings.bm25_k1, b=settings.bm25_b)
        logger.info(
            "Built BM25 index for %d products in %.2fms",
            len(self._documents),
            (perf_counter() - started_at) * 1000,
        )

    def search(self, query_tokens: list[str], limit: int) -> list[LexicalHit]:
        """Return normalized BM25 hits, stable-sorted by score and product ID."""
        if not query_tokens or not self._documents:
            return []

        raw_scores = self._bm25.get_scores(query_tokens)
        maximum = max(float(score) for score in raw_scores)
        if maximum <= 0.0:
            return []

        hits: list[LexicalHit] = []
        for document, raw_score in zip(self._documents, raw_scores):
            score = float(raw_score)
            if score <= 0.0:
                continue
            document_terms = set(document.tokens)
            matched_terms = list(
                dict.fromkeys(
                    token for token in query_tokens if token in document_terms
                )
            )
            hits.append(
                LexicalHit(
                    product_id=document.product_id,
                    raw_score=score,
                    score=score / maximum,
                    matched_terms=matched_terms,
                )
            )

        hits.sort(key=lambda hit: (-hit.score, hit.product_id))
        return hits[:limit]


@lru_cache(maxsize=1)
def get_lexical_index() -> LexicalIndex:
    """Return the cached lexical index built from the configured catalog."""
    settings = get_settings()
    return LexicalIndex(get_catalog(), settings)
