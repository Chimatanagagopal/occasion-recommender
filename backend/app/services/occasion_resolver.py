"""Normalize and resolve raw occasion text into an OccasionProfile."""

from difflib import SequenceMatcher
from functools import lru_cache
from collections import OrderedDict
from pathlib import Path
from threading import RLock
from typing import Protocol

from app.core.config import get_settings
from app.schemas.occasion import OccasionEntry, OccasionProfile
from app.services.catalog import Catalog, get_catalog
from app.services.occasions import (
    OccasionKnowledge,
    load_occasions,
    normalize_occasion_text,
)
from app.services.occasion_semantic import SemanticOccasionFallback
from app.services.search.semantic_index import get_semantic_index


class FallbackStrategy(Protocol):
    """Optional semantic fallback tried before the generic profile."""

    def resolve_fallback(
        self,
        normalised_query: str,
        raw_query: str,
    ) -> OccasionProfile | None:
        """Return a resolved profile or None when it cannot infer an occasion."""
        ...


def _profile(entry: OccasionEntry, matched_by: str, confidence: float,
              matched_text: str, alternatives: list[str] | None = None) -> OccasionProfile:
    """Build a profile from an occasion entry and match metadata."""
    return OccasionProfile(
        name=entry.name,
        matched_by=matched_by,
        confidence=confidence,
        matched_text=matched_text,
        description=entry.description,
        keywords=entry.keywords,
        category_boosts=entry.category_boosts,
        exclusive=entry.exclusive,
        related=entry.related,
        alternatives=alternatives or [],
    )


class OccasionResolver:
    """Resolve normalized user text to a known occasion profile."""

    def __init__(
        self,
        occasions_path: str | Path,
        fuzzy_cutoff: float = 0.82,
        catalog: Catalog | None = None,
        fallback: FallbackStrategy | None = None,
        knowledge: OccasionKnowledge | None = None,
    ) -> None:
        """Load knowledge and configure the resolver and optional fallback."""
        catalog_categories = catalog.categories() if catalog is not None else ()
        self._knowledge = knowledge or load_occasions(
            occasions_path,
            catalog_categories,
        )
        self._generic = self._knowledge.generic
        self._fuzzy_cutoff = fuzzy_cutoff
        self._fallback = fallback
        self._profile_cache: OrderedDict[str, OccasionProfile] = OrderedDict()
        self._cache_lock = RLock()

    @property
    def featured_names(self) -> list[str]:
        """Return featured occasion names in knowledge-file order."""
        return [
            occasion.name
            for occasion in self._knowledge.occasions
            if occasion.featured
        ]

    @property
    def occasions(self) -> list[OccasionEntry]:
        """Return the validated occasion entries used by this resolver."""
        return list(self._knowledge.occasions)

    @property
    def semantic_fallback_enabled(self) -> bool:
        """Report whether a semantic fallback is attached and available."""
        if self._fallback is None:
            return False
        available = getattr(self._fallback, "is_available", None)
        if isinstance(available, bool):
            return available
        is_available = getattr(self._fallback, "is_available", None)
        return bool(is_available()) if callable(is_available) else True

    def resolve(self, query: str) -> OccasionProfile:
        """Resolve a query, caching the normalized query result."""
        normalized = normalize_occasion_text(query)
        with self._cache_lock:
            cached = self._profile_cache.get(normalized)
            if cached is not None:
                self._profile_cache.move_to_end(normalized)
                return cached

        profile = self._resolve_normalized(normalized)
        if profile is None and self._fallback is not None:
            profile = self._fallback.resolve_fallback(normalized, query)
        if profile is None:
            profile = OccasionProfile(
                name=self._generic.name,
                matched_by="none",
                confidence=0.0,
                matched_text=normalized,
                description=self._generic.description,
                keywords=self._generic.keywords,
                category_boosts=self._generic.category_boosts,
                exclusive=self._generic.exclusive,
                related=self._generic.related,
                alternatives=[],
            )

        with self._cache_lock:
            self._profile_cache[normalized] = profile
            self._profile_cache.move_to_end(normalized)
            while len(self._profile_cache) > 1024:
                self._profile_cache.popitem(last=False)
        return profile

    @lru_cache(maxsize=1024)
    def _resolve_normalized(self, normalized: str) -> OccasionProfile | None:
        """Resolve exact, alias, contains, or fuzzy matches using normalized text."""
        for entry in self._knowledge.occasions:
            if normalize_occasion_text(entry.name) == normalized:
                return _profile(entry, "exact", 1.0, entry.name)

        for entry in self._knowledge.occasions:
            for alias in entry.aliases:
                if normalize_occasion_text(alias) == normalized:
                    return _profile(entry, "alias", 0.95, alias)

        contained_matches: list[tuple[int, str, OccasionEntry]] = []
        for entry in self._knowledge.occasions:
            phrases = [entry.name, *entry.aliases]
            for phrase in phrases:
                normalized_phrase = normalize_occasion_text(phrase)
                if len(normalized_phrase) < 4:
                    continue
                pattern = rf"(?<![a-z0-9]){escape_phrase(normalized_phrase)}(?![a-z0-9])"
                import re
                if re.search(pattern, normalized):
                    contained_matches.append(
                        (len(normalized_phrase), phrase, entry)
                    )

        if contained_matches:
            longest = max(match[0] for match in contained_matches)
            winners = [
                match
                for match in contained_matches
                if match[0] == longest
            ]
            unique_entries: list[tuple[str, OccasionEntry]] = []
            seen_names: set[str] = set()
            for _length, phrase, entry in winners:
                if entry.name not in seen_names:
                    seen_names.add(entry.name)
                    unique_entries.append((phrase, entry))
            phrase, winner = unique_entries[0]
            alternatives = [
                entry.name
                for _entry_phrase, entry in unique_entries[1:]
            ]
            return _profile(
                winner,
                "contains",
                0.7,
                phrase,
                alternatives,
            )

        if len(normalized) >= 4:
            candidates: list[tuple[float, str, OccasionEntry]] = []
            for entry in self._knowledge.occasions:
                for phrase in [entry.name, *entry.aliases]:
                    normalized_phrase = normalize_occasion_text(phrase)
                    if not normalized_phrase:
                        continue
                    ratio = SequenceMatcher(
                        None,
                        normalized,
                        normalized_phrase,
                    ).ratio()
                    if ratio >= self._fuzzy_cutoff:
                        candidates.append((ratio, phrase, entry))

            if candidates:
                ratio, phrase, entry = max(
                    candidates,
                    key=lambda candidate: candidate[0],
                )
                confidence = 0.5 + 0.4 * ratio
                return _profile(
                    entry,
                    "fuzzy",
                    min(confidence, 1.0),
                    phrase,
                )

        return None


def escape_phrase(phrase: str) -> str:
    """Escape a normalized containment phrase for a whole-word regex."""
    import re
    return re.escape(phrase)


@lru_cache(maxsize=1)
def get_occasion_resolver() -> OccasionResolver:
    """Return the process-cached occasion resolver."""
    settings = get_settings()
    catalog = get_catalog()
    semantic_index = get_semantic_index()
    knowledge = load_occasions(
        settings.occasions_path,
        catalog_categories=catalog.categories(),
    )
    fallback = SemanticOccasionFallback(
        knowledge.occasions,
        semantic_index.embedder,
        threshold=settings.occasion_semantic_threshold,
        is_available=lambda: semantic_index.available,
    )
    return OccasionResolver(
        settings.occasions_path,
        fuzzy_cutoff=settings.occasion_fuzzy_cutoff,
        catalog=catalog,
        fallback=fallback,
        knowledge=knowledge,
    )
