"""Source-neutral title matching for catalogue/global search.

The default "smart" mode tolerates common user query shapes (missing spaces,
reordered words, small typos) while staying conservative. ``"strict"`` keeps
the old contiguous normalized-substring behaviour for debugging/escape.
"""

from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher

STOPWORDS = frozenset({"a", "an", "the", "of", "and", "in", "to", "for"})
_TIER_EXACT = 5
_TIER_COMPACT = 4
_TIER_ALL_TOKENS = 3
_TIER_SUBSTRING = 2
_TIER_FUZZY = 1
_MIN_FUZZY_QUERY = 4
_MIN_FUZZY_TOKEN = 4
_FUZZY_RATIO = 0.84
_FUZZY_TOKEN_RATIO = 0.88


def normalize_text(value: str) -> str:
    """Lowercase and keep only word-like characters as space-separated tokens."""

    text = unicodedata.normalize("NFKC", str(value or ""))
    # Strip accents so "Pokémon" matches "pokemon" while preserving letters.
    text = "".join(ch for ch in unicodedata.normalize("NFKD", text)
                   if not unicodedata.combining(ch))
    text = text.casefold()
    return " ".join(re.findall(r"[^\W_]+", text, re.UNICODE))


def compact_text(value: str) -> str:
    return normalize_text(value).replace(" ", "")


def _tokens(value: str) -> list[str]:
    text = normalize_text(value)
    return text.split() if text else []


def _meaningful(tokens: list[str]) -> list[str]:
    return [token for token in tokens if token not in STOPWORDS]


def _anchor_present(query_tokens: list[str], title_tokens: list[str]) -> bool:
    """Require at least one meaningful query token to be clearly present."""

    query = _meaningful(query_tokens)
    if not query:
        return False
    title = list(title_tokens)
    title_set = set(title)
    for token in query:
        if token in title_set:
            return True
        if len(token) < _MIN_FUZZY_TOKEN:
            continue
        prefix = token[:4]
        if any(candidate.startswith(prefix) or token.startswith(candidate[:4]) for candidate in title):
            return True
        if any(SequenceMatcher(None, token, candidate).ratio() >= 0.72 for candidate in title):
            return True
    # As a fallback for split-vs-compact forms ("spiderman" vs "spider","man"),
    # allow a strong compact similarity anchor.
    compact_query = "".join(query)
    compact_title = "".join(title)
    if compact_query and compact_title:
        if compact_title.startswith(compact_query[:4]) or compact_query.startswith(compact_title[:4]):
            return SequenceMatcher(None, compact_query, compact_title).ratio() >= 0.72
    return False


def match_score(title: str, query: str, *, mode: str = "smart"
                ) -> tuple[int, float] | None:
    """Return ``(tier, score)`` when *query* matches *title*, else ``None``.

    Higher is better. The score is only meaningful within a tier.
    """

    normalized_title = normalize_text(title)
    normalized_query = normalize_text(query)
    if not normalized_query:
        return None
    if not normalized_title:
        return None

    if mode == "strict":
        return (_TIER_SUBSTRING, 1.0) if normalized_query in normalized_title else None

    if normalized_title == normalized_query:
        return (_TIER_EXACT, 1.0)

    compact_title = normalized_title.replace(" ", "")
    compact_query = normalized_query.replace(" ", "")
    if compact_query and compact_title == compact_query:
        return (_TIER_COMPACT, 1.0)
    if compact_query and compact_query in compact_title:
        # Compact containment (e.g. spiderman in spidermanbrandnewday) is useful but weaker.
        compact_score = len(compact_query) / max(len(compact_title), 1)
        # Don't let a tiny fragment match a long title as a strong compact hit.
        title_tokens = _tokens(normalized_title)
        query_tokens = _tokens(normalized_query)
        if _anchor_present(query_tokens, title_tokens):
            return (_TIER_COMPACT, compact_score)

    title_tokens = normalized_title.split()
    query_tokens = normalized_query.split()
    meaningful_query = _meaningful(query_tokens)
    meaningful_title = _meaningful(title_tokens)
    meaningful_title_set = set(meaningful_title)

    if meaningful_query and all(
        token in meaningful_title_set or (len(token) >= 4 and token in compact_title)
        for token in meaningful_query
    ):
        # Prefer tighter matches (fewer extra title tokens).
        coverage = len(meaningful_query) / max(len(meaningful_title_set), 1)
        order_bonus = 0.05 if _ordered_subsequence(
            [t for t in meaningful_query if t in meaningful_title_set], title_tokens
        ) else 0.0
        return (_TIER_ALL_TOKENS, coverage + order_bonus)

    if normalized_query in normalized_title:
        return (_TIER_SUBSTRING, len(normalized_query) / max(len(normalized_title), 1))

    fuzzy = _fuzzy_score(normalized_title, normalized_query, title_tokens, query_tokens)
    if fuzzy is not None:
        return (_TIER_FUZZY, fuzzy)
    return None


def _ordered_subsequence(needles: list[str], haystack: list[str]) -> bool:
    pos = 0
    for needle in needles:
        try:
            found = haystack.index(needle, pos)
        except ValueError:
            return False
        pos = found + 1
    return True


def _fuzzy_score(title: str, query: str, title_tokens: list[str],
                 query_tokens: list[str]) -> float | None:
    if len(query.replace(" ", "")) < _MIN_FUZZY_QUERY:
        return None
    if not _anchor_present(query_tokens, title_tokens):
        return None

    compact_title = title.replace(" ", "")
    compact_query = query.replace(" ", "")
    ratio = SequenceMatcher(None, compact_query, compact_title).ratio()
    if ratio >= _FUZZY_RATIO:
        return ratio

    # Token-level typo tolerance: every meaningful query token must closely match
    # some title token. This catches "spidrman" without matching unrelated titles.
    meaningful_query = [t for t in _meaningful(query_tokens) if len(t) >= 3]
    if not meaningful_query:
        return None
    title_pool = [t for t in title_tokens if len(t) >= 3]
    if not title_pool:
        return None
    matched = 0
    total = 0.0
    for token in meaningful_query:
        best = max(SequenceMatcher(None, token, candidate).ratio() for candidate in title_pool)
        if best < _FUZZY_TOKEN_RATIO:
            return None
        matched += 1
        total += best
    if matched == len(meaningful_query):
        return (total / matched) - 0.05
    return None


def matches(title: str, query: str | None, *, mode: str = "smart") -> bool:
    if not query:
        return True
    return match_score(title, query, mode=mode) is not None


__all__ = ["compact_text", "match_score", "matches", "normalize_text"]
