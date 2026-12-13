"""Load and validate the optional occasion merchandising knowledge file."""

import json
import logging
import unicodedata
from pathlib import Path
from typing import Iterable

from pydantic import BaseModel, ValidationError

from app.schemas.occasion import OccasionEntry

logger = logging.getLogger(__name__)


class OccasionKnowledge(BaseModel):
    """Validated occasion knowledge file."""

    version: int
    generic: OccasionEntry
    occasions: list[OccasionEntry]


def normalize_occasion_text(text: str) -> str:
    """Normalize text for exact, containment, alias, and fuzzy matching."""
    decomposed = unicodedata.normalize("NFKD", text)
    without_accents = "".join(
        character
        for character in decomposed
        if not unicodedata.combining(character)
    )
    without_accents = without_accents.casefold().replace("'", "").replace("’", "")
    normalized = "".join(
        character if character.isalnum() else " "
        for character in without_accents
    )
    return " ".join(normalized.split())


def load_occasions(
    path: str | Path,
    catalog_categories: Iterable[str] = (),
) -> OccasionKnowledge:
    """Load occasion knowledge and fail fast on invalid merchandising data."""
    knowledge_path = Path(path)
    try:
        with knowledge_path.open(encoding="utf-8") as knowledge_file:
            payload = json.load(knowledge_file)
    except FileNotFoundError as error:
        raise ValueError(f"Occasion knowledge file not found: {knowledge_path}") from error
    except json.JSONDecodeError as error:
        raise ValueError(
            f"Invalid JSON in occasion knowledge file {knowledge_path}: {error}"
        ) from error

    if not isinstance(payload, dict):
        raise ValueError("Occasion knowledge JSON must contain an object.")

    for required_field in ("version", "generic", "occasions"):
        if required_field not in payload:
            raise ValueError(f"Missing required occasion knowledge field: {required_field}")

    generic = payload.get("generic")
    if not isinstance(generic, dict):
        raise ValueError("The occasion knowledge 'generic' field must be an object.")
    for required_field in ("name", "description", "keywords"):
        if required_field not in generic:
            raise ValueError(
                f"Missing required generic occasion field: {required_field}"
            )

    occasions = payload.get("occasions")
    if not isinstance(occasions, list):
        raise ValueError("The occasion knowledge 'occasions' field must be an array.")

    for index, occasion in enumerate(occasions):
        if not isinstance(occasion, dict):
            raise ValueError(f"Occasion entry {index} must be an object.")
        for required_field in ("name", "aliases", "description", "keywords"):
            if required_field not in occasion:
                raise ValueError(
                    f"Missing required field '{required_field}' in occasion entry {index}"
                )

    try:
        knowledge = OccasionKnowledge.model_validate(payload)
    except ValidationError as error:
        raise ValueError(f"Invalid occasion knowledge file {knowledge_path}: {error}") from error

    names: dict[str, str] = {}
    alias_owners: dict[str, str] = {}
    for occasion in knowledge.occasions:
        normalized_name = normalize_occasion_text(occasion.name)
        if not normalized_name:
            raise ValueError("Occasion names must contain at least one alphanumeric character.")
        if normalized_name in names:
            raise ValueError(
                f"Duplicate occasion name after normalisation: {occasion.name}"
            )
        names[normalized_name] = occasion.name

        for alias in [occasion.name, *occasion.aliases]:
            normalized_alias = normalize_occasion_text(alias)
            if not normalized_alias:
                continue
            owner = alias_owners.get(normalized_alias)
            if owner is not None and owner != occasion.name:
                raise ValueError(
                    f"Alias '{alias}' is used by both {owner} and {occasion.name}"
                )
            alias_owners[normalized_alias] = occasion.name

        for category, weight in occasion.category_boosts.items():
            if not 0.0 <= weight <= 1.0:
                raise ValueError(
                    f"Category boost weight for '{category}' in '{occasion.name}' "
                    "must be between 0 and 1"
                )

    known_names = {
        normalize_occasion_text(occasion.name)
        for occasion in knowledge.occasions
    }
    for occasion in [knowledge.generic, *knowledge.occasions]:
        for related_name in occasion.related:
            if normalize_occasion_text(related_name) not in known_names:
                logger.warning(
                    "Occasion '%s' references unknown related occasion '%s'.",
                    occasion.name,
                    related_name,
                )

    for category, weight in knowledge.generic.category_boosts.items():
        if not 0.0 <= weight <= 1.0:
            raise ValueError(
                f"Category boost weight for '{category}' in the generic profile "
                "must be between 0 and 1"
            )

    catalog_category_set = set(catalog_categories)
    for occasion in knowledge.occasions:
        if not occasion.keywords:
            logger.warning("Occasion '%s' has no keywords.", occasion.name)
        for category in occasion.category_boosts:
            if category not in catalog_category_set:
                logger.warning(
                    "Occasion '%s' boosts unknown category label '%s'.",
                    occasion.name,
                    category,
                )

    return knowledge


def load_occasion_knowledge(
    path: str | Path,
    catalog_categories: Iterable[str] = (),
) -> OccasionKnowledge:
    """Compatibility alias for loading occasion knowledge data."""
    return load_occasions(path, catalog_categories)
