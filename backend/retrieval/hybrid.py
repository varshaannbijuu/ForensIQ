"""Forensic hybrid retrieval orchestration with provenance and branch diagnostics."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from backend.evidence.evidence_registry import get_connection
from backend.retrieval.lexical import search_bm25, search_fuzzy_manglish, search_trigram
from backend.retrieval.query import classify_query
from backend.retrieval.semantic import RetrievalUnavailable, search_dense
from backend.retrieval.transliteration import TransliterationUnavailable, generate_candidates

RRF_K = 60


def _exact_identifier_search(identifiers: list[dict[str, str]], limit: int, *, case_id: str | None = None, all_cases: bool = False) -> list[dict[str, Any]]:
    found = []
    with get_connection() as connection:
        for identifier in identifiers:
            scope = "1=1" if all_cases else ("e.case_id IS NULL" if case_id is None else "e.case_id = ?")
            params = (identifier["value"], limit) if all_cases or case_id is None else (identifier["value"], case_id, limit)
            rows = connection.execute(f"""SELECT c.chunk_id,c.evidence_id,e.case_id,e.file_name,e.sha256 AS file_sha256,
                e.source_reference,c.chunk_text,c.page_number,c.message_number,c.char_offset_start,
                c.char_offset_end,c.extraction_id FROM chunks c JOIN evidence e ON e.evidence_id=c.evidence_id
                WHERE instr(lower(c.chunk_text),lower(?)) > 0 AND {scope} LIMIT ?""", params).fetchall()
            for row in rows:
                found.append({**dict(row), "branch": "identifier_exact", "identifier": identifier, "rank": 1, "score": 1.0})
    return found


def _fuse(branches: dict[str, list[dict[str, Any]]], mode: str, weights: dict[str, float] | None = None) -> list[dict[str, Any]]:
    aggregate: dict[str, dict[str, Any]] = {}
    normalized_scores: dict[str, dict[str, float]] = {}
    if mode == "weighted":
        for branch_name, rows in branches.items():
            measured = [(row["chunk_id"], row.get("score")) for row in rows if isinstance(row.get("score"), (int, float))]
            if not measured:
                normalized_scores[branch_name] = {}
                continue
            scores = [float(score) for _, score in measured]
            low, high = min(scores), max(scores)
            normalized_scores[branch_name] = {
                chunk_id: (1.0 if high == low else (float(score) - low) / (high - low))
                for chunk_id, score in measured
            }
    for branch_name, rows in branches.items():
        weight = 1.0 if mode == "rrf" else float((weights or {}).get(branch_name, 0.0))
        for rank, row in enumerate(rows, 1):
            chunk_id = row["chunk_id"]
            item = aggregate.setdefault(chunk_id, {**row, "branch_ranks": {}, "branch_scores": {}, "final_score": 0.0})
            branch_rank = int(row.get("rank", rank))
            item["branch_ranks"][branch_name] = branch_rank
            item["branch_scores"][branch_name] = row.get("score")
            if mode == "rrf":
                item["final_score"] += 1.0 / (RRF_K + branch_rank)
            else:
                item["final_score"] += weight * normalized_scores.get(branch_name, {}).get(chunk_id, 0.0)
    for row in aggregate.values():
        if "identifier_exact" in row["branch_ranks"]:
            row["final_score"] += 1000.0
    return sorted(aggregate.values(), key=lambda row: (-row["final_score"], row["chunk_id"]))


def search_hybrid(query: str, limit: int = 10, mode: str = "rrf", weights: dict[str, float] | None = None, *, case_id: str | None = None, all_cases: bool = False) -> dict[str, Any]:
    if len(query) > 500:
        raise ValueError("query must be at most 500 characters")
    if not 1 <= limit <= 50:
        raise ValueError("limit must be between 1 and 50")
    if mode not in {"rrf", "weighted"}:
        raise ValueError("mode must be rrf or weighted")
    if mode == "weighted":
        if not weights or any(value < 0 for value in weights.values()) or sum(weights.values()) <= 0:
            raise ValueError("weighted mode requires non-negative, non-zero development weights")
    classification = classify_query(query)
    branch_results: dict[str, list[dict[str, Any]]] = {}
    branch_status: dict[str, str] = {}

    branch_results["bm25_original"] = search_bm25(query, limit, case_id=case_id, all_cases=all_cases)
    branch_status["bm25_original"] = "available"
    if len(query.strip()) >= 3:
        branch_results["trigram"] = search_trigram(query, limit, case_id=case_id, all_cases=all_cases)
        branch_status["trigram"] = "available"

    exact = _exact_identifier_search(classification["identifiers"], limit, case_id=case_id, all_cases=all_cases)
    if exact:
        branch_results["identifier_exact"] = exact
        branch_status["identifier_exact"] = "available"
    elif classification["identifiers"]:
        branch_results["identifier_exact"] = []
        branch_status["identifier_exact"] = "no_exact_match"

    candidates = [{"text": query, "score": None, "kind": "original", "source_word": None}]
    if classification["query_class"] == "MANGLISH_CODEMIXED":
        try:
            candidates = generate_candidates(query)
            transliteration_results = []
            seen = set()
            for candidate in candidates[1:]:
                for row in search_bm25(candidate["text"], limit, case_id=case_id, all_cases=all_cases):
                    key = (row["chunk_id"], candidate["text"])
                    if key not in seen:
                        transliteration_results.append({**row, "branch": "transliteration_bm25", "candidate": candidate})
                        seen.add(key)
            # Keep the best rank per chunk and retain the candidate that caused it.
            dedup: dict[str, dict[str, Any]] = {}
            for row in transliteration_results:
                dedup.setdefault(row["chunk_id"], row)
            branch_results["transliteration_bm25"] = list(dedup.values())[:limit]
            branch_status["transliteration_bm25"] = "available"
        except TransliterationUnavailable as error:
            branch_status["transliteration_bm25"] = str(error)
            branch_results["fuzzy_edit_distance"] = search_fuzzy_manglish(query, limit, case_id=case_id, all_cases=all_cases)
            branch_status["fuzzy_edit_distance"] = "available" if branch_results["fuzzy_edit_distance"] else "no_fuzzy_matches"

    try:
        branch_results["dense"] = search_dense(query, limit=limit, case_id=case_id, all_cases=all_cases)
        branch_status["dense"] = "available"
    except RetrievalUnavailable as error:
        branch_status["dense"] = str(error)

    ranked = _fuse(branch_results, mode, weights)[:limit]
    for position, row in enumerate(ranked, 1):
        row["final_rank"] = position
        row["retrieval_method"] = "+".join(row["branch_ranks"].keys())
    return {
        "query": query,
        "classification": classification,
        "branches": branch_status,
        "transliteration_candidates": candidates,
        "ranking": mode,
        "scope": {"kind": "all_cases" if all_cases else ("legacy_unassigned" if case_id is None else "case"), "case_id": case_id},
        "results": ranked,
    }
