"""Unicode-safe derived text normalization for retrieval."""

from __future__ import annotations

import re
import unicodedata

_SPACE_RE = re.compile(r"\s+")
_EDGE_PUNCTUATION_RE = re.compile(r"(?<!\w)[.,;!?]+|[.,;!?]+(?!\w)", re.UNICODE)
_PUNCTUATION_TRANSLATION = str.maketrans({
    "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
    "\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-", "\u2014": "-",
})


def normalize_text(text: str) -> str:
    """Return a search-only NFC/casefolded representation, preserving ID punctuation."""
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    value = unicodedata.normalize("NFC", text).translate(_PUNCTUATION_TRANSLATION)
    value = "".join(char for char in value if char in "\n\t " or not unicodedata.category(char).startswith("C"))
    value = _EDGE_PUNCTUATION_RE.sub(" ", value)
    value = _SPACE_RE.sub(" ", value).strip()
    return value.casefold()
