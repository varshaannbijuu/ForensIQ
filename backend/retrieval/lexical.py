"""SQLite FTS5 lexical and trigram retrieval over provenance-linked chunks."""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from typing import Any

from backend.evidence.evidence_registry import get_connection
from backend.retrieval.normalization import normalize_text
from backend.retrieval.transliteration import similarity

CHUNKING_VERSION = "1"
CHUNKING_METHOD = "paragraph_window"
DEFAULT_CHUNK_CHARS = 900
_QUERY_TOKEN_RE = re.compile(r"[\w@.+/#:-]+", re.UNICODE)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def initialize_lexical_indexes() -> None:
    """Create retrieval-owned derived storage and FTS5 branch indexes."""
    with get_connection() as connection:
        connection.execute("""CREATE TABLE IF NOT EXISTS retrieval_documents (
            chunk_id TEXT PRIMARY KEY,
            normalized_text TEXT NOT NULL,
            normalization_version TEXT NOT NULL,
            indexed_at TEXT NOT NULL,
            FOREIGN KEY(chunk_id) REFERENCES chunks(chunk_id) ON DELETE CASCADE
        )""")
        connection.execute("""CREATE VIRTUAL TABLE IF NOT EXISTS retrieval_fts
            USING fts5(chunk_id UNINDEXED, normalized_text,
            tokenize = 'unicode61 remove_diacritics 0 tokenchars ''@.+/#:-''')""")
        connection.execute("""CREATE VIRTUAL TABLE IF NOT EXISTS retrieval_trigram_fts
            USING fts5(chunk_id UNINDEXED, normalized_text, tokenize='trigram')""")


def _chunk_ranges(text: str, max_chars: int) -> list[tuple[int, int]]:
    """Split at paragraph or whitespace boundaries without losing offsets."""
    if max_chars < 64:
        raise ValueError("max_chars must be at least 64")
    ranges: list[tuple[int, int]] = []
    start = 0
    length = len(text)
    while start < length:
        while start < length and text[start].isspace():
            start += 1
        if start >= length:
            break
        limit = min(start + max_chars, length)
        end = limit
        if limit < length:
            newline = text.rfind("\n", start, limit)
            whitespace = text.rfind(" ", start, limit)
            split = max(newline, whitespace)
            if split > start + max_chars // 2:
                end = split
        while end > start and text[end - 1].isspace():
            end -= 1
        if end <= start:
            end = limit
        ranges.append((start, end))
        start = end
    return ranges


def ensure_chunks(max_chars: int = DEFAULT_CHUNK_CHARS) -> int:
    """Create stable chunks for extractions that do not yet have chunks."""
    created = 0
    with get_connection() as connection:
        extractions = connection.execute("SELECT extraction_id,evidence_id,extracted_text FROM extractions ORDER BY extraction_timestamp, extraction_id").fetchall()
        for extraction in extractions:
            present = connection.execute("SELECT 1 FROM chunks WHERE extraction_id = ? LIMIT 1", (extraction["extraction_id"],)).fetchone()
            if present or not extraction["extracted_text"]:
                continue
            source = extraction["extracted_text"]
            for number, (start, end) in enumerate(_chunk_ranges(source, max_chars)):
                chunk_text = source[start:end]
                chunk_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"forensiq:chunk:{extraction['extraction_id']}:{CHUNKING_VERSION}:{start}:{end}"))
                connection.execute("""INSERT OR IGNORE INTO chunks(
                    chunk_id,evidence_id,extraction_id,chunk_text,chunk_number,page_number,
                    message_number,char_offset_start,char_offset_end,chunking_method,chunking_version
                ) VALUES (?,?,?,?,?,NULL,NULL,?,?,?,?)""", (
                    chunk_id, extraction["evidence_id"], extraction["extraction_id"],
                    chunk_text, number, start, end, CHUNKING_METHOD, CHUNKING_VERSION,
                ))
                created += 1
    return created


def _index_row(connection, chunk_id: str, text: str) -> None:
    normalized = normalize_text(text)
    connection.execute("INSERT OR REPLACE INTO retrieval_documents VALUES (?,?,?,?)", (chunk_id, normalized, "unicode-nfc-casefold-v1", _now()))
    connection.execute("DELETE FROM retrieval_fts WHERE chunk_id = ?", (chunk_id,))
    connection.execute("DELETE FROM retrieval_trigram_fts WHERE chunk_id = ?", (chunk_id,))
    connection.execute("INSERT INTO retrieval_fts(chunk_id,normalized_text) VALUES (?,?)", (chunk_id, normalized))
    connection.execute("INSERT INTO retrieval_trigram_fts(chunk_id,normalized_text) VALUES (?,?)", (chunk_id, normalized))


def rebuild_lexical_indexes(max_chars: int = DEFAULT_CHUNK_CHARS) -> dict[str, int]:
    """Rebuild lexical indexes from authoritative extractions and chunk rows."""
    created_chunks = ensure_chunks(max_chars)
    initialize_lexical_indexes()
    with get_connection() as connection:
        connection.execute("DELETE FROM retrieval_fts")
        connection.execute("DELETE FROM retrieval_trigram_fts")
        connection.execute("DELETE FROM retrieval_documents")
        chunks = connection.execute("SELECT chunk_id,chunk_text FROM chunks ORDER BY chunk_id").fetchall()
        for row in chunks:
            _index_row(connection, row["chunk_id"], row["chunk_text"])
        return {"indexed_chunks": len(chunks), "created_chunks": created_chunks}


def index_chunk(chunk_id: str) -> bool:
    """Index one existing chunk, returning False if its provenance row is absent."""
    initialize_lexical_indexes()
    with get_connection() as connection:
        row = connection.execute("SELECT chunk_text FROM chunks WHERE chunk_id = ?", (chunk_id,)).fetchone()
        if row is None:
            connection.execute("DELETE FROM retrieval_fts WHERE chunk_id = ?", (chunk_id,))
            connection.execute("DELETE FROM retrieval_trigram_fts WHERE chunk_id = ?", (chunk_id,))
            connection.execute("DELETE FROM retrieval_documents WHERE chunk_id = ?", (chunk_id,))
            return False
        _index_row(connection, chunk_id, row["chunk_text"])
        return True


def _match_expression(query: str) -> str:
    tokens = _QUERY_TOKEN_RE.findall(normalize_text(query))
    if not tokens:
        return ""
    return " OR ".join('"' + token.replace('"', '""') + '"' for token in tokens)


def _result_rows(sql: str, parameters: tuple[Any, ...]) -> list[dict[str, Any]]:
    with get_connection() as connection:
        rows = connection.execute(sql, parameters).fetchall()
    return [dict(row) for row in rows]


_RESULT_SELECT = """SELECT c.chunk_id,c.evidence_id,e.case_id,e.file_name,e.sha256 AS file_sha256,
    e.source_reference,c.chunk_text,c.page_number,c.message_number,c.char_offset_start,
    c.char_offset_end,c.extraction_id,e.file_path AS stored_path,bm25({index}) AS bm25_raw
    FROM {index} JOIN chunks c ON c.chunk_id = {index}.chunk_id
    JOIN evidence e ON e.evidence_id = c.evidence_id
    WHERE {index} MATCH ? ORDER BY bm25({index}) LIMIT ?"""


def _scope_clause(case_id: str | None, all_cases: bool, alias: str = "e") -> tuple[str, tuple[Any, ...]]:
    if all_cases:
        return "1=1", ()
    if case_id is None:
        return f"{alias}.case_id IS NULL", ()
    return f"{alias}.case_id = ?", (case_id,)


def search_bm25(query: str, limit: int = 10, *, case_id: str | None = None, all_cases: bool = False) -> list[dict[str, Any]]:
    if not query.strip():
        return []
    if len(query) > 500:
        raise ValueError("query must be at most 500 characters")
    if not 1 <= limit <= 50:
        raise ValueError("limit must be between 1 and 50")
    initialize_lexical_indexes()
    expression = _match_expression(query)
    if not expression:
        return []
    scope, scope_params = _scope_clause(case_id, all_cases)
    sql = _RESULT_SELECT.format(index="retrieval_fts").replace("WHERE retrieval_fts MATCH ?", f"WHERE retrieval_fts MATCH ? AND {scope}")
    results = _result_rows(sql, (expression, *scope_params, limit))
    for rank, result in enumerate(results, 1):
        result.update({"branch": "bm25", "rank": rank, "score": -float(result.pop("bm25_raw"))})
    return results


def search_trigram(query: str, limit: int = 10, *, case_id: str | None = None, all_cases: bool = False) -> list[dict[str, Any]]:
    if not query.strip():
        return []
    if len(query) > 500:
        raise ValueError("query must be at most 500 characters")
    if not 1 <= limit <= 50:
        raise ValueError("limit must be between 1 and 50")
    normalized = normalize_text(query)
    if len(normalized) < 3:
        return []
    initialize_lexical_indexes()
    expression = '"' + normalized.replace('"', '""') + '"'
    scope, scope_params = _scope_clause(case_id, all_cases)
    sql = _RESULT_SELECT.format(index="retrieval_trigram_fts").replace("WHERE retrieval_trigram_fts MATCH ?", f"WHERE retrieval_trigram_fts MATCH ? AND {scope}")
    results = _result_rows(sql, (expression, *scope_params, limit))
    for rank, result in enumerate(results, 1):
        result.update({"branch": "trigram", "rank": rank, "score": -float(result.pop("bm25_raw"))})
    return results


def search_fuzzy_manglish(query: str, limit: int = 10, threshold: float = 0.72, *, case_id: str | None = None, all_cases: bool = False) -> list[dict[str, Any]]:
    """Bounded character-level fallback over Latin words in derived chunk text."""
    if not 0.5 <= threshold <= 1.0:
        raise ValueError("threshold must be between 0.5 and 1.0")
    if not 1 <= limit <= 50:
        raise ValueError("limit must be between 1 and 50")
    tokens = [token for token in _QUERY_TOKEN_RE.findall(normalize_text(query)) if token.isalpha() and token.isascii() and len(token) >= 4]
    if not tokens:
        return []
    with get_connection() as connection:
        scope, scope_params = _scope_clause(case_id, all_cases)
        rows = connection.execute(f"""SELECT d.chunk_id,d.normalized_text FROM retrieval_documents d
            JOIN chunks c ON c.chunk_id=d.chunk_id JOIN evidence e ON e.evidence_id=c.evidence_id
            WHERE {scope} ORDER BY d.chunk_id LIMIT 10000""", scope_params).fetchall()
        best: dict[str, tuple[float, str]] = {}
        for row in rows:
            document_tokens = [token for token in _QUERY_TOKEN_RE.findall(row["normalized_text"]) if token.isalpha() and token.isascii() and len(token) >= 4]
            for token in tokens:
                score = max((similarity(token, candidate) for candidate in document_tokens), default=0.0)
                if score >= threshold and (row["chunk_id"] not in best or score > best[row["chunk_id"]][0]):
                    best[row["chunk_id"]] = (score, token)
        ranked_ids = sorted(best, key=lambda key: (-best[key][0], key))[:limit]
    if not ranked_ids:
        return []
    placeholders = ",".join("?" for _ in ranked_ids)
    result_by_id = {row["chunk_id"]: row for row in _result_rows(
        f"""SELECT c.chunk_id,c.evidence_id,e.case_id,e.file_name,e.sha256 AS file_sha256,e.source_reference,
        c.chunk_text,c.page_number,c.message_number,c.char_offset_start,c.char_offset_end,c.extraction_id
        FROM chunks c JOIN evidence e ON e.evidence_id=c.evidence_id WHERE c.chunk_id IN ({placeholders})""", tuple(ranked_ids))}
    return [{**result_by_id[chunk_id], "branch": "fuzzy_edit_distance", "rank": rank,
             "score": best[chunk_id][0], "matched_query_token": best[chunk_id][1]}
            for rank, chunk_id in enumerate(ranked_ids, 1) if chunk_id in result_by_id]


def search_lexical(query: str, limit: int = 10) -> dict[str, Any]:
    """Return independently ranked BM25 and trigram branches with provenance."""
    return {
        "query": query,
        "normalized_query": normalize_text(query),
        "bm25": search_bm25(query, limit),
        "trigram": search_trigram(query, limit),
    }
