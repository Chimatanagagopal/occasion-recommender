"""Text processing shared by catalog documents and search queries."""

import re
import unicodedata

_STOPWORDS = frozenset(
    {
        "the",
        "and",
        "for",
        "with",
        "our",
        "your",
        "of",
        "in",
        "to",
        "a",
        "an",
        "is",
        "are",
        "this",
        "that",
        "it",
        "each",
        "every",
        "or",
        "as",
        "at",
        "be",
        "we",
        "you",
        "can",
        "will",
        "all",
        "from",
        "so",
        "if",
        "no",
        "not",
        "but",
        "more",
        "any",
        "has",
        "have",
        "was",
        "were",
        "between",
        "within",
        "into",
        "over",
        "under",
        "during",
        "about",
        "new",
        "also",
        "just",
        "very",
        "there",
        "their",
        "them",
        "they",
    }
)
_WORD_PATTERN = re.compile(r"[a-z0-9]+")


def stem_token(token: str) -> str:
    """Apply a light English stemmer with intentionally limited rules.

    It changes trailing "ies" to "y", and strips trailing "es" or "s" for
    words longer than three characters. It does not handle irregular words,
    infixes, or context, and keeps words ending in "ss" unchanged.
    """
    stemmed = token.casefold()
    if len(stemmed) > 3 and stemmed.endswith("ies"):
        return f"{stemmed[:-3]}y"
    if (
        len(stemmed) > 3
        and not stemmed.endswith("ss")
        and stemmed.endswith("es")
    ):
        if stemmed.endswith(("ses", "xes", "zes", "ches", "shes")):
            return stemmed[:-2]
        return stemmed[:-1]
    if (
        len(stemmed) > 3
        and not stemmed.endswith("ss")
        and stemmed.endswith("s")
    ):
        return stemmed[:-1]
    return stemmed


def tokenize(text: str) -> list[str]:
    """Casefold, accent-normalize, stopword-filter, and stem text."""
    decomposed = unicodedata.normalize("NFKD", text)
    accentless = "".join(
        character
        for character in decomposed
        if not unicodedata.combining(character)
    )
    accentless = accentless.casefold().replace("'", "").replace("’", "")
    tokens = _WORD_PATTERN.findall(accentless)
    return [
        stem_token(token)
        for token in tokens
        if token not in _STOPWORDS and len(token) >= 2
    ]
