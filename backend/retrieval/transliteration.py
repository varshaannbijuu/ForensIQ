"""AI4Bharat IndicXlit adapter and edit-distance fallback helpers."""

from __future__ import annotations

import os
import re
import threading
from dataclasses import dataclass
from typing import Any

_ENGINE = None
_LOCK = threading.Lock()
_TOKEN_RE = re.compile(r"[\w@.+/#:-]+|[^\w\s]+|\s+", re.UNICODE)
_IDENTIFIER_RE = re.compile(
    r"(?:[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}|(?<!\w)\+?\d[\d(). -]{5,}\d(?!\w)|(?<!\w)[0-9a-fA-F]{64}(?!\w)|\b[A-Za-z][A-Za-z0-9_-]*[-_]\d{2,}[-_]\d+\b)",
    re.UNICODE,
)
_MALAYALAM_RE = re.compile(r"[\u0D00-\u0D7F]")


class TransliterationUnavailable(RuntimeError):
    """IndicXlit is not installed or cannot initialize its local model."""


@dataclass(frozen=True)
class TransliterationCandidate:
    text: str
    score: float | None
    source_word: str | None


def edit_distance(left: str, right: str) -> int:
    """Levenshtein distance using O(min(n,m)) memory."""
    if len(left) < len(right):
        left, right = right, left
    previous = list(range(len(right) + 1))
    for row, left_char in enumerate(left, 1):
        current = [row]
        for column, right_char in enumerate(right, 1):
            current.append(min(current[-1] + 1, previous[column] + 1, previous[column - 1] + (left_char != right_char)))
        previous = current
    return previous[-1]


def similarity(left: str, right: str) -> float:
    denominator = max(len(left), len(right), 1)
    return 1.0 - edit_distance(left.casefold(), right.casefold()) / denominator


def _engine():
    global _ENGINE
    if _ENGINE is not None:
        return _ENGINE
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    with _LOCK:
        if _ENGINE is not None:
            return _ENGINE
        try:
            from ai4bharat.transliteration import XlitEngine
        except ImportError as error:
            raise TransliterationUnavailable("IndicXlit is not installed; transliteration retrieval is unavailable.") from error
        try:
            _ENGINE = XlitEngine("ml", beam_width=8, rescore=True)
        except Exception as error:
            raise TransliterationUnavailable("IndicXlit could not load its locally installed Malayalam model.") from error
    return _ENGINE


def generate_candidates(query: str, topk: int = 5, max_candidates: int = 12) -> list[dict[str, Any]]:
    """Generate distinct query variants while shielding identifiers and native Malayalam."""
    if not 1 <= topk <= 10 or not 1 <= max_candidates <= 32:
        raise ValueError("topk or max_candidates is outside the supported range")
    spans = list(_TOKEN_RE.finditer(query))
    identifier_spans = [(match.start(), match.end()) for match in _IDENTIFIER_RE.finditer(query)]
    protected = lambda start, end: any(start < protected_end and end > protected_start for protected_start, protected_end in identifier_spans)
    token_alternatives: list[tuple[str, list[tuple[str, float | None]]]] = []
    engine = None
    for match in spans:
        token = match.group(0)
        if token.isspace() or not token.isalpha() or _MALAYALAM_RE.search(token) or protected(match.start(), match.end()):
            continue
        engine = engine or _engine()
        try:
            raw = engine.translit_word(token, lang_code="ml", topk=topk)
        except Exception as error:
            raise TransliterationUnavailable("IndicXlit failed while generating candidates.") from error
        if isinstance(raw, dict):
            raw = raw.get("ml", [])
        candidates = [(value, None) for value in raw if isinstance(value, str) and value]
        if candidates:
            token_alternatives.append((token, candidates[:topk]))
    variants: list[dict[str, Any]] = [{"text": query, "score": None, "source_word": None, "kind": "original"}]
    # Add one-word substitutions independently to limit combinatorial growth.
    for token, candidates in token_alternatives:
        match = next(item for item in spans if item.group(0) == token)
        for candidate, score in candidates:
            rendered = query[:match.start()] + candidate + query[match.end():]
            if rendered != query and all(item["text"] != rendered for item in variants):
                variants.append({"text": rendered, "score": score, "source_word": token, "kind": "indicxlit"})
                if len(variants) >= max_candidates:
                    return variants
    return variants
