"""Explainable query classification and identifier extraction."""

from __future__ import annotations

import re
from typing import Any

IDENTIFIER_PATTERNS = {
    "email": re.compile(r"(?<![\w.+-])[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}(?![\w.-])"),
    "sha256": re.compile(r"(?<![0-9a-fA-F])[0-9a-fA-F]{64}(?![0-9a-fA-F])"),
    "case_id": re.compile(r"\b[A-Za-z][A-Za-z0-9]*[-_][A-Za-z0-9_-]*\d{2,}[-_][A-Za-z0-9_-]+\b"),
    "date": re.compile(r"\b(?:\d{4}[-/]\d{1,2}[-/]\d{1,2}|\d{1,2}[-/]\d{1,2}[-/]\d{2,4})\b"),
    "phone": re.compile(r"(?<!\w)\+?\d[\d(). -]{5,}\d(?!\w)"),
}
_MALAYALAM = re.compile(r"[\u0D00-\u0D7F]")
_ROMAN_MALAYALAM_HINTS = {
    "ente", "njan", "njaan", "anu", "aanu", "alla", "alle", "evide", "evidaya",
    "aaru", "enth", "entha", "pinne", "koodi", "kandu", "paranju", "vannu",
}


def detect_identifiers(query: str) -> list[dict[str, str]]:
    found = []
    seen = set()
    for kind, pattern in IDENTIFIER_PATTERNS.items():
        for match in pattern.finditer(query):
            value = match.group(0)
            key = (kind, value.casefold())
            if key not in seen:
                found.append({"type": kind, "value": value})
                seen.add(key)
    return found


def classify_query(query: str) -> dict[str, Any]:
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must be a non-empty string")
    identifiers = detect_identifiers(query)
    if identifiers and len(identifiers) == 1 and query.strip() == identifiers[0]["value"]:
        label, reason = "IDENTIFIER", "query is an exact structured identifier"
    elif _MALAYALAM.search(query) and re.search(r"[A-Za-z]", query):
        label, reason = "MANGLISH_CODEMIXED", "query contains Malayalam and Latin script"
    elif _MALAYALAM.search(query):
        label, reason = "NATIVE_MALAYALAM", "query contains Malayalam script"
    elif set(re.findall(r"[A-Za-z]+", query.casefold())) & _ROMAN_MALAYALAM_HINTS:
        label, reason = "MANGLISH_CODEMIXED", "query contains common Romanised Malayalam markers"
    elif identifiers:
        label, reason = "IDENTIFIER", "query contains a structured identifier"
    else:
        label, reason = "ENGLISH_CONCEPTUAL", "fallback for Latin-script conceptual queries"
    return {"query_class": label, "reason": reason, "identifiers": identifiers}
