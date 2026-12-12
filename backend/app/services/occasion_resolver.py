"""Normalize and resolve raw occasion text into an OccasionProfile."""

from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path
from typing import Protocol

from app.core.config import get_settings
from app.schemas.occasion import OccasionEntry, OccasionProfile
from app.services.catalog import Catalog, get_catalog
from app.services.occasions import load_occasions, normalize_occasion_text


class FallbackStrategy(Protocol):
    """Optional semantic fallback tried before the generic profile."""

    def resolve(self, query: str) -> OccasionProfile | None:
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
    ) -> None:
        """Load knowledge and configure the resolver and optional fallback."""
        catalog_categories = catalog.categories() if catalog is not None else ()
        self._knowledge = load_occasions(occasions_path, catalog_categories)
        self._generic = self._knowledge.generic
        self._fuzzy_cutoff = fuzzy_cutoff
        self._fallback = fallback

    @property
    def featured_names(self) -> list[str]:
        """Return featured occasion names in knowledge-file order."""
        return [
            occasion.name
            for occasion in self._knowledge.occasions
            if occasion.featured
        ]

    def resolve(self, query: str) -> OccasionProfile:
        """Resolve a query, caching the normalized query result."""
        normalized = normalize_occasion_text(query)
        return self._resolve_normalized(normalized)

    @lru_cache(maxsize=1024)
    def _resolve_normalized(self, normalized: str) -> OccasionProfile:
        """Run resolution against an already-normalized query."""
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

        if self._fallback is not None:
            fallback_profile = self._fallback.resolve(normalized)
            if fallback_profile is not None:
                return fallback_profile

        return OccasionProfile(
            name=self._generic.name,
            matched_by="none",
            confidence=0.0,
            matched_text=normalized,
            description=self._generic.description,
            keywords=self._generic.keywords,
            category_boosts=self._generic.category_boosts,
            alternatives=[],
        )


def escape_phrase(phrase: str) -> str:
    """Escape a normalized containment phrase for a whole-word regex."""
    import re
    return re.escape(phrase)


@lru_cache(maxsize=1)
def get_occasion_resolver() -> OccasionResolver:
    """Return the process-cached occasion resolver."""
    settings = get_settings()
    catalog = get_catalog()
    return OccasionResolver(
        settings.occasions_path,
        fuzzy_cutoff=settings.occasion_fuzzy_cutoff,
        catalog=catalog,
    )
