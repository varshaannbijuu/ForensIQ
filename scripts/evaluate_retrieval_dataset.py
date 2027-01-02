"""Reproducible graded retrieval evaluation for the existing ForensIQ engine.

Evaluates the actual ForensIQ implementations inside an isolated temporary
SQLite database and FAISS index directory (production ``data/forensiq.db`` and
``data/index/`` are never touched):

  - A_bm25:                backend.retrieval.lexical.search_bm25 (SQLite FTS5)
  - B_bge_m3:              backend.retrieval.semantic.search_dense (BGE-M3 + FAISS IndexFlatIP)
  - C_hybrid_bm25_bge_rrf: backend.retrieval.hybrid._fuse({"bm25_original", "dense"}, "rrf")
  - D_full_search_hybrid:  backend.retrieval.hybrid.search_hybrid (all active branches)

Supports graded relevance judgments (0-3) and enforces a strict human-approval
gate before evaluating the held-out test split.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import sys
import tempfile
import time
from collections import defaultdict
from datetime import datetime, timezone
from math import log2
from pathlib import Path
from typing import Any

import psutil

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.evidence import evidence_registry as registry
from backend.retrieval import hybrid as hybrid_mod
from backend.retrieval import lexical as lexical_mod
from backend.retrieval import semantic as semantic_mod
from backend.retrieval import transliteration as translit_mod
from backend.retrieval.query import classify_query
from backend.schemas.contracts import ChunkRecord, EvidenceChunkContract, EvidenceRecord, ExtractionRecord

BENCH_DIR = ROOT / "research" / "retrieval_evaluation"
LEGACY_DATASET_PATH = ROOT / "docs" / "retrieval_dataset_v1.json"


# ---------------------------------------------------------------------------
# Graded IR metrics (0-3 relevance scale)
# ---------------------------------------------------------------------------

def graded_query_metrics(
    ranked_ids: list[str],
    qrels_for_query: dict[str, int],
    *,
    k: int = 10,
) -> dict[str, Any]:
    """Compute Recall@5, Recall@10, MRR, and graded nDCG@10.

    - Positive relevance for Recall and MRR uses grade >= 1.
    - Also emits strong_recall_at_5 / strong_recall_at_10 for grade >= 2.
    - Graded nDCG@10 uses standard gain (2**rel - 1) / log2(rank + 1).
    - Queries with zero positive judgments are flagged ``excluded_from_macro=True``
      so callers can transparently document and exclude them from macro averages.
    """
    if k < 1:
        raise ValueError("k must be positive")
    # Deduplicate while preserving first rank order
    dedup_ranked: list[str] = []
    seen: set[str] = set()
    for cid in ranked_ids:
        if cid not in seen:
            dedup_ranked.append(cid)
            seen.add(cid)

    positives = {cid: rel for cid, rel in qrels_for_query.items() if rel > 0}
    strong = {cid for cid, rel in qrels_for_query.items() if rel >= 2}
    if not positives:
        return {
            "excluded_from_macro": True,
            "num_relevant": 0,
            "num_strong_relevant": 0,
            "recall_at_5": None,
            "recall_at_10": None,
            "strong_recall_at_5": None,
            "strong_recall_at_10": None,
            "mrr": None,
            "ndcg_at_10": None,
            "first_relevant_rank": None,
        }

    top5 = set(dedup_ranked[:5])
    top10 = set(dedup_ranked[:10])
    hit_ranks = [rank for rank, cid in enumerate(dedup_ranked, 1) if cid in positives]
    first_rank = hit_ranks[0] if hit_ranks else None
    mrr = (1.0 / first_rank) if first_rank is not None else 0.0

    dcg10 = 0.0
    for rank, cid in enumerate(dedup_ranked[:10], 1):
        rel = qrels_for_query.get(cid, 0)
        if rel > 0:
            dcg10 += (2 ** rel - 1) / log2(rank + 1)

    ideal_rels = sorted(positives.values(), reverse=True)[:10]
    idcg10 = sum((2 ** rel - 1) / log2(rank + 1) for rank, rel in enumerate(ideal_rels, 1))
    ndcg10 = (dcg10 / idcg10) if idcg10 > 0 else 0.0

    return {
        "excluded_from_macro": False,
        "num_relevant": len(positives),
        "num_strong_relevant": len(strong),
        "recall_at_5": len(top5 & set(positives)) / len(positives),
        "recall_at_10": len(top10 & set(positives)) / len(positives),
        "strong_recall_at_5": (len(top5 & strong) / len(strong)) if strong else None,
        "strong_recall_at_10": (len(top10 & strong) / len(strong)) if strong else None,
        "mrr": mrr,
        "ndcg_at_10": ndcg10,
        "first_relevant_rank": first_rank,
    }


def macro_average(metric_rows: list[dict[str, Any]]) -> dict[str, Any]:
    included = [r for r in metric_rows if not r.get("excluded_from_macro")]
    excluded_count = len(metric_rows) - len(included)
    if not included:
        return {
            "query_count": 0,
            "excluded_count": excluded_count,
            "recall_at_5": 0.0,
            "recall_at_10": 0.0,
            "strong_recall_at_5": 0.0,
            "strong_recall_at_10": 0.0,
            "mrr": 0.0,
            "ndcg_at_10": 0.0,
        }
    out: dict[str, Any] = {"query_count": len(included), "excluded_count": excluded_count}
    for key in ("recall_at_5", "recall_at_10", "mrr", "ndcg_at_10"):
        out[key] = sum(float(r[key]) for r in included) / len(included)
    for key in ("strong_recall_at_5", "strong_recall_at_10"):
        vals = [float(r[key]) for r in included if r.get(key) is not None]
        out[key] = (sum(vals) / len(vals)) if vals else None
    return out


def fuse_rrf_custom(branches: dict[str, list[dict[str, Any]]], *, rrf_k: int = 60, id_boost: float = 1000.0) -> list[dict[str, Any]]:
    """Mirror hybrid._fuse(mode='rrf') with parameterized rrf_k/id_boost for ablations."""
    aggregate: dict[str, dict[str, Any]] = {}
    for branch_name, rows in branches.items():
        for rank, row in enumerate(rows, 1):
            cid = row["chunk_id"]
            item = aggregate.setdefault(cid, {**row, "branch_ranks": {}, "branch_scores": {}, "final_score": 0.0})
            branch_rank = int(row.get("rank", rank))
            item["branch_ranks"][branch_name] = branch_rank
            item["branch_scores"][branch_name] = row.get("score")
            item["final_score"] += 1.0 / (rrf_k + branch_rank)
    if id_boost:
        for row in aggregate.values():
            if "identifier_exact" in row["branch_ranks"]:
                row["final_score"] += id_boost
    return sorted(aggregate.values(), key=lambda row: (-row["final_score"], row["chunk_id"]))


def search_bm25_raw_no_norm(query: str, limit: int = 10, *, case_id: str | None = None, all_cases: bool = False) -> list[dict[str, Any]]:
    """Ablation: bypass normalize_text and send raw whitespace-split tokens to FTS5."""
    if not query.strip():
        return []
    tokens = [tok for tok in query.split() if tok.strip()]
    if not tokens:
        return []
    expression = " OR ".join('"' + tok.replace('"', '""') + '"' for tok in tokens)
    scope, scope_params = lexical_mod._scope_clause(case_id, all_cases)
    sql = lexical_mod._RESULT_SELECT.format(index="retrieval_fts").replace(
        "WHERE retrieval_fts MATCH ?",
        f"WHERE retrieval_fts MATCH ? AND {scope}",
    )
    results = lexical_mod._result_rows(sql, (expression, *scope_params, limit))
    for rank, result in enumerate(results, 1):
        result.update({"branch": "bm25_raw", "rank": rank, "score": -float(result.pop("bm25_raw"))})
    return results


# ---------------------------------------------------------------------------
# Benchmark loading & isolated DB setup
# ---------------------------------------------------------------------------

def load_benchmark(bench_dir: Path, version: str = "1.0") -> tuple[list[dict], dict, dict, dict]:
    corpus_path = bench_dir / f"corpus_v{version}.jsonl"
    manifest_path = bench_dir / f"dataset_manifest_v{version}.json"
    queries_path = bench_dir / f"queries_v{version}.json"
    qrels_path = bench_dir / f"qrels_v{version}.json"
    for p in (corpus_path, manifest_path, queries_path, qrels_path):
        if not p.is_file():
            raise FileNotFoundError(f"Required benchmark file missing: {p}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    actual_sha = hashlib.sha256(corpus_path.read_bytes()).hexdigest()
    if actual_sha != manifest["sha256_corpus_jsonl"]:
        raise ValueError(
            f"Frozen corpus SHA-256 mismatch! manifest={manifest['sha256_corpus_jsonl']} actual={actual_sha}"
        )
    docs = [json.loads(line) for line in corpus_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(docs) == manifest["document_count"], "Document count mismatch against manifest"
    queries_payload = json.loads(queries_path.read_text(encoding="utf-8"))
    qrels_payload = json.loads(qrels_path.read_text(encoding="utf-8"))
    return docs, manifest, queries_payload, qrels_payload


def check_scenario_disjointness(queries: list[dict], qrels_rows: list[dict]) -> dict[str, Any]:
    by_split_cases: dict[str, set[str]] = defaultdict(set)
    by_split_scenarios: dict[str, set[str]] = defaultdict(set)
    q_split = {q["query_id"]: q["split"] for q in queries}
    for q in queries:
        by_split_scenarios[q["split"]].add(q["scenario_id"])
    for r in qrels_rows:
        if r["relevance"] > 0:
            by_split_cases[q_split[r["query_id"]]].add(r["case_id"])
    case_overlap = sorted(by_split_cases.get("development", set()) & by_split_cases.get("test", set()))
    scen_overlap = sorted(by_split_scenarios.get("development", set()) & by_split_scenarios.get("test", set()))
    return {
        "disjoint": not case_overlap and not scen_overlap,
        "case_overlap": case_overlap,
        "scenario_overlap": scen_overlap,
        "development_cases": sorted(by_split_cases.get("development", set())),
        "test_cases": sorted(by_split_cases.get("test", set())),
    }


def setup_isolated_db(docs: list[dict], work: Path) -> dict[str, Any]:
    db_path = work / "benchmark_v1.sqlite"
    registry.DATABASE_PATH = db_path
    registry.initialize_database()
    case_seen: set[str] = set()
    for d in docs:
        if d["case_id"] not in case_seen:
            registry.create_case(
                d["case_label"],
                f"Synthetic benchmark case ({d['split']} split)",
                "open",
                case_id=d["case_id"],
            )
            case_seen.add(d["case_id"])
        src = work / f"{d['document_id']}.txt"
        src.write_text(d["text"], encoding="utf-8", newline="\n")
        sha = hashlib.sha256(src.read_bytes()).hexdigest()
        registry.register_evidence(
            str(src),
            sha,
            {"extension": ".txt", "actual_extension": ".txt"},
            {"benchmark_category": d["category"], "benchmark_language": d["language"]},
            {"extraction_status": "success", "content": d["text"]},
            case_id=d["case_id"],
            evidence_id=d["evidence_id"],
            original_filename=d["filename"],
            source_reference=d["source_reference"],
        )
    created_chunks = lexical_mod.ensure_chunks()
    # Map benchmark chunk IDs deterministically while keeping offsets untouched
    with registry.get_connection() as conn:
        for d in docs:
            rows = conn.execute(
                "SELECT chunk_id, chunk_number FROM chunks WHERE evidence_id = ? ORDER BY chunk_number",
                (d["evidence_id"],),
            ).fetchall()
            if len(rows) != 1:
                raise ValueError(f"Expected 1 chunk for {d['evidence_id']}, got {len(rows)}")
            conn.execute("UPDATE chunks SET chunk_id = ? WHERE chunk_id = ?", (d["chunk_id"], rows[0]["chunk_id"]))
    lex_info = lexical_mod.rebuild_lexical_indexes()
    return {
        "db_path": str(db_path),
        "cases_created": len(case_seen),
        "evidence_registered": len(docs),
        "chunks_created_by_forensiq": created_chunks,
        **lex_info,
    }


def _scope_kwargs(query: dict) -> dict[str, Any]:
    if query.get("case_id"):
        return {"case_id": query["case_id"], "all_cases": False}
    return {"case_id": None, "all_cases": True}


def _write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str] | None = None) -> None:
    if not rows and not fieldnames:
        path.write_text("", encoding="utf-8")
        return
    cols = fieldnames or list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c) for c in cols})


# ---------------------------------------------------------------------------
# Additional evaluations (provenance, metadata, duplicates, contradictions)
# ---------------------------------------------------------------------------

def evaluate_provenance(docs: list[dict], raw_results_by_method: dict[str, dict[str, list[dict]]]) -> dict[str, Any]:
    doc_by_chunk = {d["chunk_id"]: d for d in docs}
    required_fields = (
        "chunk_id", "evidence_id", "case_id", "file_name",
        "file_sha256", "source_reference", "extraction_id",
        "char_offset_start", "char_offset_end", "chunk_text",
    )
    total_hits = 0
    complete_hits = 0
    sha_matches = 0
    offset_matches = 0
    contract_valid = 0
    contract_errors: list[str] = []
    per_method: dict[str, dict[str, Any]] = {}

    with registry.get_connection() as conn:
        evidence_cache = {r["evidence_id"]: dict(r) for r in conn.execute("SELECT * FROM evidence")}
        extraction_cache = {r["extraction_id"]: dict(r) for r in conn.execute("SELECT * FROM extractions")}
        chunk_cache = {r["chunk_id"]: dict(r) for r in conn.execute("SELECT * FROM chunks")}

    # Validate Pydantic EvidenceChunkContract across ALL 100 benchmark chunks
    for d in docs:
        ev = evidence_cache[d["evidence_id"]]
        ch = chunk_cache[d["chunk_id"]]
        ex = extraction_cache[ch["extraction_id"]]
        try:
            ev_rec = EvidenceRecord(
                evidence_id=ev["evidence_id"],
                case_id=ev["case_id"],
                original_filename=ev["file_name"],
                source_reference=ev["source_reference"],
                stored_path=ev["file_path"],
                detected_file_type=ev["detected_file_type"],
                declared_file_extension=".txt",
                file_size=ev["file_size"],
                sha256=ev["sha256"],
                acquisition_timestamp=ev.get("acquisition_timestamp"),
                ingestion_timestamp=ev["created_at"],
                processing_status=ev["processing_status"],
            )
            ex_rec = ExtractionRecord(
                extraction_id=ex["extraction_id"],
                evidence_id=ex["evidence_id"],
                extracted_text=ex["extracted_text"],
                parser_name=ex["parser_name"],
                parser_version=ex["parser_version"],
                extraction_timestamp=ex["extraction_timestamp"],
                extraction_status=ex["extraction_status"],
                extraction_metadata=json.loads(ex["extraction_metadata"] or "{}"),
            )
            ch_rec = ChunkRecord(**ch)
            EvidenceChunkContract(evidence=ev_rec, extraction=ex_rec, chunk=ch_rec)
            contract_valid += 1
        except Exception as exc:
            contract_errors.append(f"{d['chunk_id']}: {exc}")

    for method, by_q in raw_results_by_method.items():
        m_total = m_complete = m_sha = m_offset = 0
        for qid, rows in by_q.items():
            for row in rows:
                m_total += 1
                total_hits += 1
                if all(row.get(f) is not None for f in required_fields):
                    m_complete += 1
                    complete_hits += 1
                d = doc_by_chunk.get(row["chunk_id"])
                if d and row.get("file_sha256") == d["sha256"]:
                    m_sha += 1
                    sha_matches += 1
                ex = extraction_cache.get(row.get("extraction_id"))
                if ex is not None:
                    s, e = row.get("char_offset_start"), row.get("char_offset_end")
                    if s is not None and e is not None and ex["extracted_text"][s:e] == row.get("chunk_text"):
                        m_offset += 1
                        offset_matches += 1
        per_method[method] = {
            "total_retrieved_results": m_total,
            "complete_provenance_count": m_complete,
            "complete_provenance_rate": (m_complete / m_total) if m_total else 0.0,
            "sha256_match_rate": (m_sha / m_total) if m_total else 0.0,
            "offset_slice_exact_match_rate": (m_offset / m_total) if m_total else 0.0,
        }

    return {
        "corpus_contract_validation": {
            "total_chunks": len(docs),
            "valid_evidence_chunk_contracts": contract_valid,
            "contract_pass_rate": contract_valid / len(docs),
            "errors": contract_errors,
        },
        "retrieval_provenance_overall": {
            "total_retrieved_results": total_hits,
            "complete_provenance_rate": (complete_hits / total_hits) if total_hits else 0.0,
            "sha256_match_rate": (sha_matches / total_hits) if total_hits else 0.0,
            "offset_slice_exact_match_rate": (offset_matches / total_hits) if total_hits else 0.0,
        },
        "per_method": per_method,
        "note": "search_fuzzy_manglish omits stored_path (not in required_fields above). All corpus files written with UTF-8 LF newlines to match manifest SHA-256 digests.",
    }


def evaluate_metadata_filtering(docs: list[dict], queries: list[dict]) -> dict[str, Any]:
    cases = sorted({d["case_id"] for d in docs})
    probe_results = []
    # Check legacy_unassigned isolation (no doc has case_id IS NULL in this benchmark)
    legacy_bm25 = lexical_mod.search_bm25("incident report", limit=10, case_id=None, all_cases=False)
    legacy_dense = semantic_mod.search_dense("incident report", "bge-m3", limit=10, case_id=None, all_cases=False)
    legacy_hybrid = hybrid_mod.search_hybrid("incident report", limit=10, case_id=None, all_cases=False)["results"]

    total_checks = 0
    zero_leakage = 0
    for cid in cases:
        for method_name, rows in (
            ("bm25", lexical_mod.search_bm25("missing seal log", limit=10, case_id=cid, all_cases=False)),
            ("dense", semantic_mod.search_dense("missing seal log", "bge-m3", limit=10, case_id=cid, all_cases=False)),
            ("hybrid", hybrid_mod.search_hybrid("missing seal log", limit=10, case_id=cid, all_cases=False)["results"]),
        ):
            total_checks += 1
            leaked = [r["chunk_id"] for r in rows if r["case_id"] != cid]
            if not leaked:
                zero_leakage += 1
            probe_results.append({
                "case_id": cid,
                "method": method_name,
                "returned": len(rows),
                "leaked_count": len(leaked),
                "passed": not leaked,
            })

    # Unsupported metadata filters documented honestly
    unsupported_filters = [
        "evidence_type / category filter (not exposed in search_bm25, search_dense, search_hybrid, or POST /api/search)",
        "language filter (not exposed)",
        "date / timestamp range filter (not exposed)",
        "evidence_id filter (not exposed)",
        "tag / seal_status filter (not exposed)",
    ]

    return {
        "case_filter_checks": total_checks,
        "case_filter_zero_leakage_passes": zero_leakage,
        "case_filter_accuracy": zero_leakage / total_checks if total_checks else 0.0,
        "legacy_unassigned_isolation": {
            "bm25_returned": len(legacy_bm25),
            "dense_returned": len(legacy_dense),
            "hybrid_returned": len(legacy_hybrid),
            "passed": len(legacy_bm25) == 0 and len(legacy_dense) == 0 and len(legacy_hybrid) == 0,
        },
        "unsupported_metadata_filters": unsupported_filters,
        "probe_details": probe_results,
    }


def evaluate_duplicates_and_contradictions(docs: list[dict], split_queries: list[dict], raw_results: dict[str, dict[str, list[dict]]]) -> dict[str, Any]:
    # 1. Exact SHA-256 duplicate lookup vs near-duplicate semantic similarity (Case 01)
    c01_incident = next(d for d in docs if d["case_label"] == "CASE-2027-014" and d["category"] == "incident_report")
    c01_dup_note = next(d for d in docs if d["case_label"] == "CASE-2027-014" and d["category"] == "analyst_note")
    exact_hits = registry.find_evidence_by_hash(c01_incident["sha256"])
    near_dup_exact_hits = registry.find_evidence_by_hash(c01_dup_note["sha256"])
    # Check cosine similarity using actual BGE-M3 embeddings
    vecs = semantic_mod.encode_documents([c01_incident["text"], c01_dup_note["text"]], "bge-m3")
    cosine_sim = float((vecs[0] * vecs[1]).sum())

    # 2. Contradiction retrieval (NOT automated contradiction detection!)
    contradiction_queries = [q for q in split_queries if q["query_type"] == "contradictory_evidence"]
    contradiction_checks = []
    for q in contradiction_queries:
        for method in ("A_bm25", "B_bge_m3", "C_hybrid_bm25_bge_rrf", "D_full_search_hybrid"):
            rows = raw_results[method][q["query_id"]]
            top10 = {r["chunk_id"] for r in rows[:10]}
            # Count how many distinct evidence categories for that scenario's conflict appear
            cats = sorted({next(d["category"] for d in docs if d["chunk_id"] == cid) for cid in top10})
            contradiction_checks.append({
                "query_id": q["query_id"],
                "method": method,
                "retrieved_top10_count": len(top10),
                "categories_in_top10": cats,
            })

    return {
        "duplicate_detection": {
            "exact_sha256_capability": "SUPPORTED (evidence_registry.find_evidence_by_hash)",
            "semantic_near_duplicate_capability": "NOT IMPLEMENTED (no automated near-duplicate deduplication endpoint or pipeline)",
            "case01_incident_sha256": c01_incident["sha256"],
            "case01_analyst_note_sha256": c01_dup_note["sha256"],
            "sha256_exact_match_on_incident": len(exact_hits) == 1 and exact_hits[0]["evidence_id"] == c01_incident["evidence_id"],
            "sha256_flags_near_duplicate_as_exact": c01_incident["sha256"] == c01_dup_note["sha256"],
            "bge_m3_cosine_similarity_incident_vs_near_duplicate": cosine_sim,
            "near_duplicate_own_hash_found": len(near_dup_exact_hits) == 1,
        },
        "contradiction_detection": {
            "automated_contradiction_detection_capability": "NOT IMPLEMENTED (retrieval only; no NLI/stance/conflict classifier exists in ForensIQ)",
            "note": "Retrieving two conflicting witness statements does NOT constitute contradiction detection.",
            "conflict_retrieval_samples": contradiction_checks,
        },
    }


# ---------------------------------------------------------------------------
# Main benchmark runner
# ---------------------------------------------------------------------------

def run_benchmark(split: str, *, allow_unapproved: bool = False, version: str = "1.0") -> int:
    docs, manifest, queries_payload, qrels_payload = load_benchmark(BENCH_DIR, version)
    queries = queries_payload["queries"]
    qrels_rows = qrels_payload["qrels"]

    leakage = check_scenario_disjointness(queries, qrels_rows)
    if not leakage["disjoint"]:
        raise RuntimeError(f"Scenario/case leakage detected between dev and test: {leakage}")

    human_approved = bool(qrels_payload.get("human_approved", False))
    human_approved_count = int(qrels_payload.get("human_approved_count", 0))
    if split in ("test", "all") and not human_approved and not allow_unapproved:
        blocked = {
            "status": "blocked_pending_human_approval",
            "requested_split": split,
            "human_approved": human_approved,
            "human_approved_count": human_approved_count,
            "total_qrel_rows": len(qrels_rows),
            "message": (
                "Held-out test evaluation refused: qrels_v1.0.json has human_approved=false. "
                "Complete independent human review in human_review_worksheet_v1.0.md / qrels_v1.0.csv, "
                "set human_approved=true in qrels_v1.0.json, and re-run."
            ),
        }
        print(json.dumps(blocked, indent=2))
        return 2

    target_splits = {"development", "test"} if split == "all" else {split}
    selected_queries = [q for q in queries if q["split"] in target_splits]
    qrels_map: dict[str, dict[str, int]] = defaultdict(dict)
    for r in qrels_rows:
        qrels_map[r["query_id"]][r["chunk_id"]] = int(r["relevance"])

    os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"

    old_db = registry.DATABASE_PATH
    old_idx = os.getenv("FORENSIQ_INDEX_DIR")
    process = psutil.Process()
    started_at = datetime.now(timezone.utc).isoformat()

    try:
        with tempfile.TemporaryDirectory(prefix="forensiq-bench-v1-", ignore_cleanup_errors=True) as tmp:
            work = Path(tmp)
            t0 = time.perf_counter()
            db_stats = setup_isolated_db(docs, work)
            lexical_seconds = time.perf_counter() - t0

            os.environ["FORENSIQ_INDEX_DIR"] = str(work / "faiss-index")
            rss_before = process.memory_info().rss
            t1 = time.perf_counter()
            dense_build = semantic_mod.rebuild_vector_index("bge-m3")
            dense_seconds = time.perf_counter() - t1
            rss_after = process.memory_info().rss

            # Core 4 methods: A (BM25), B (BGE-M3), C (pure BM25+BGE RRF), D (full search_hybrid)
            raw_results: dict[str, dict[str, list[dict[str, Any]]]] = {
                "A_bm25": {},
                "B_bge_m3": {},
                "C_hybrid_bm25_bge_rrf": {},
                "D_full_search_hybrid": {},
            }
            latencies_ms: dict[str, list[float]] = {m: [] for m in raw_results}
            query_classes: dict[str, dict[str, Any]] = {}
            branch_cache_10: dict[str, dict[str, list[dict[str, Any]]]] = {}
            branch_cache_50: dict[str, dict[str, list[dict[str, Any]]]] = {}
            hybrid_diag: dict[str, dict[str, Any]] = {}

            for q in selected_queries:
                qid = q["query_id"]
                qtext = q["query"]
                scope = _scope_kwargs(q)
                query_classes[qid] = classify_query(qtext)

                t = time.perf_counter()
                bm25_10 = lexical_mod.search_bm25(qtext, limit=10, **scope)
                latencies_ms["A_bm25"].append((time.perf_counter() - t) * 1000)

                t = time.perf_counter()
                dense_10 = semantic_mod.search_dense(qtext, "bge-m3", limit=10, **scope)
                latencies_ms["B_bge_m3"].append((time.perf_counter() - t) * 1000)

                t = time.perf_counter()
                fused_c = hybrid_mod._fuse({"bm25_original": bm25_10, "dense": dense_10}, "rrf")[:10]
                for rank, row in enumerate(fused_c, 1):
                    row["final_rank"] = rank
                latencies_ms["C_hybrid_bm25_bge_rrf"].append(
                    latencies_ms["A_bm25"][-1] + latencies_ms["B_bge_m3"][-1] + (time.perf_counter() - t) * 1000
                )

                t = time.perf_counter()
                full_res = hybrid_mod.search_hybrid(qtext, limit=10, mode="rrf", **scope)
                latencies_ms["D_full_search_hybrid"].append((time.perf_counter() - t) * 1000)

                raw_results["A_bm25"][qid] = bm25_10
                raw_results["B_bge_m3"][qid] = dense_10
                raw_results["C_hybrid_bm25_bge_rrf"][qid] = fused_c
                raw_results["D_full_search_hybrid"][qid] = full_res["results"]
                hybrid_diag[qid] = {
                    "classification": full_res["classification"],
                    "branches": full_res["branches"],
                    "scope": full_res["scope"],
                }

                # Deeper candidate cache (limit=50) for ablation studies — reuses same engine!
                bm25_50 = lexical_mod.search_bm25(qtext, limit=50, **scope)
                trigram_50 = lexical_mod.search_trigram(qtext, limit=50, **scope) if len(qtext.strip()) >= 3 else []
                exact_50 = hybrid_mod._exact_identifier_search(query_classes[qid]["identifiers"], 50, **scope)
                fuzzy_50 = (
                    lexical_mod.search_fuzzy_manglish(qtext, limit=50, **scope)
                    if query_classes[qid]["query_class"] == "MANGLISH_CODEMIXED"
                    else []
                )
                dense_50 = semantic_mod.search_dense(qtext, "bge-m3", limit=50, **scope)
                branch_cache_10[qid] = {
                    "bm25_original": bm25_10,
                    "dense": dense_10,
                    "trigram": trigram_50[:10],
                    "identifier_exact": exact_50[:10],
                    "fuzzy_edit_distance": fuzzy_50[:10],
                }
                branch_cache_50[qid] = {
                    "bm25_original": bm25_50,
                    "dense": dense_50,
                    "trigram": trigram_50,
                    "identifier_exact": exact_50,
                    "fuzzy_edit_distance": fuzzy_50,
                }

            # Per-query graded metrics
            per_query_rows: list[dict[str, Any]] = []
            metrics_by_method: dict[str, list[dict[str, Any]]] = defaultdict(list)
            for method, by_q in raw_results.items():
                for q in selected_queries:
                    qid = q["query_id"]
                    ranked_ids = [r["chunk_id"] for r in by_q[qid]]
                    m = graded_query_metrics(ranked_ids, qrels_map[qid], k=10)
                    row = {
                        "method": method,
                        "query_id": qid,
                        "scenario_id": q["scenario_id"],
                        "split": q["split"],
                        "query_type": q["query_type"],
                        "query_language": q["query_language"],
                        "target_category": q["target_category"],
                        "query_class_detected": query_classes[qid]["query_class"],
                        "scoped_case_id": q.get("case_id") or "",
                        **m,
                    }
                    per_query_rows.append(row)
                    metrics_by_method[method].append(row)

            # Overall, per-language, per-category, per-query-type macro comparisons
            overall_rows = []
            for method in raw_results:
                agg = macro_average(metrics_by_method[method])
                overall_rows.append({
                    "method": method,
                    "split": split,
                    "mean_latency_ms": sum(latencies_ms[method]) / len(latencies_ms[method]),
                    **agg,
                })

            def _group_compare(field: str) -> list[dict[str, Any]]:
                out = []
                values = sorted({q[field] for q in selected_queries})
                for val in values:
                    for method in raw_results:
                        subset = [r for r in metrics_by_method[method] if r[field] == val]
                        out.append({field: val, "method": method, **macro_average(subset)})
                return out

            per_lang_rows = _group_compare("query_language")
            per_cat_rows = _group_compare("target_category")
            per_qtype_rows = _group_compare("query_type")

            # Ablations (dev-safe: weighted tuning ONLY runs on development queries!)
            ablation_rows: list[dict[str, Any]] = []

            def _record_ablation(name: str, group: str, rankings: dict[str, list[str]], notes: str = "") -> None:
                ms = [graded_query_metrics(rankings[q["query_id"]], qrels_map[q["query_id"]], k=10) for q in selected_queries]
                ablation_rows.append({"ablation": name, "group": group, **macro_average(ms), "notes": notes})

            _record_ablation("bm25_with_normalize_text", "preprocessing", {qid: [r["chunk_id"] for r in rows] for qid, rows in raw_results["A_bm25"].items()}, "Default ForensIQ normalize_text (unicode-nfc-casefold-v1)")
            bm25_raw = {q["query_id"]: [r["chunk_id"] for r in search_bm25_raw_no_norm(q["query"], limit=10, **_scope_kwargs(q))] for q in selected_queries}
            _record_ablation("bm25_raw_no_normalization", "preprocessing", bm25_raw, "Bypass normalize_text; whitespace-split quoted FTS5 MATCH")

            _record_ablation("bge_m3_dense_only", "core", {qid: [r["chunk_id"] for r in rows] for qid, rows in raw_results["B_bge_m3"].items()}, "BAAI/bge-m3 + FAISS IndexFlatIP")

            for rk in (20, 40, 60, 100):
                rk_rankings = {
                    q["query_id"]: [r["chunk_id"] for r in fuse_rrf_custom({"bm25_original": branch_cache_10[q["query_id"]]["bm25_original"], "dense": branch_cache_10[q["query_id"]]["dense"]}, rrf_k=rk, id_boost=0.0)[:10]]
                    for q in selected_queries
                }
                _record_ablation(f"rrf_bm25_bge_k{rk}_depth10", "rrf_constant", rk_rankings, f"Pure 2-branch RRF, k={rk}, candidate_depth=10")

            for depth, cache in ((10, branch_cache_10), (25, branch_cache_50), (50, branch_cache_50)):
                d_rankings = {
                    q["query_id"]: [r["chunk_id"] for r in fuse_rrf_custom({"bm25_original": cache[q["query_id"]]["bm25_original"][:depth], "dense": cache[q["query_id"]]["dense"][:depth]}, rrf_k=60, id_boost=0.0)[:10]]
                    for q in selected_queries
                }
                _record_ablation(f"rrf_bm25_bge_k60_depth{depth}", "candidate_depth", d_rankings, f"Pure 2-branch RRF, k=60, candidate_depth={depth}")

            # Full hybrid branch ablations
            _record_ablation("full_hybrid_all_active_branches", "full_hybrid", {qid: [r["chunk_id"] for r in rows] for qid, rows in raw_results["D_full_search_hybrid"].items()}, "Actual search_hybrid (BM25 + trigram + identifier_exact + fuzzy fallback + dense)")
            _record_ablation(
                "full_hybrid_no_trigram",
                "full_hybrid",
                {
                    q["query_id"]: [
                        r["chunk_id"] for r in fuse_rrf_custom(
                            {k: v for k, v in branch_cache_10[q["query_id"]].items() if k != "trigram" and v},
                            rrf_k=60, id_boost=1000.0,
                        )[:10]
                    ]
                    for q in selected_queries
                },
                "Disables trigram branch",
            )
            _record_ablation(
                "full_hybrid_no_fuzzy_manglish",
                "full_hybrid",
                {
                    q["query_id"]: [
                        r["chunk_id"] for r in fuse_rrf_custom(
                            {k: v for k, v in branch_cache_10[q["query_id"]].items() if k != "fuzzy_edit_distance" and v},
                            rrf_k=60, id_boost=1000.0,
                        )[:10]
                    ]
                    for q in selected_queries
                },
                "Disables Manglish Levenshtein edit-distance fallback",
            )
            _record_ablation(
                "full_hybrid_no_id_boost",
                "full_hybrid",
                {
                    q["query_id"]: [
                        r["chunk_id"] for r in fuse_rrf_custom(
                            {k: v for k, v in branch_cache_10[q["query_id"]].items() if v},
                            rrf_k=60, id_boost=0.0,
                        )[:10]
                    ]
                    for q in selected_queries
                },
                "Removes +1000.0 exact identifier promotion",
            )

            # Development-only weighted fusion grid search
            dev_tuned_weights = None
            if split == "development":
                best = None
                for dw in [round(i / 10, 1) for i in range(11)]:
                    w = {"bm25_original": round(1.0 - dw, 1), "dense": dw}
                    w_rankings = {
                        q["query_id"]: [
                            r["chunk_id"] for r in hybrid_mod._fuse(
                                {"bm25_original": branch_cache_10[q["query_id"]]["bm25_original"], "dense": branch_cache_10[q["query_id"]]["dense"]},
                                "weighted",
                                w,
                            )[:10]
                        ]
                        for q in selected_queries
                    }
                    agg = macro_average([graded_query_metrics(w_rankings[q["query_id"]], qrels_map[q["query_id"]], k=10) for q in selected_queries])
                    cand = (agg["ndcg_at_10"], agg["mrr"], -dw, w, agg)
                    if best is None or cand[:3] > best[:3]:
                        best = cand
                dev_tuned_weights = best[3]
                ablation_rows.append({
                    "ablation": f"weighted_bm25_bge_dev_tuned_{dev_tuned_weights['bm25_original']}_{dev_tuned_weights['dense']}",
                    "group": "weighted_fusion_dev_only",
                    **best[4],
                    "notes": "Grid-searched on development split only (dense weight 0.0..1.0 step 0.1).",
                })

            # Check actual IndicXlit availability
            try:
                translit_mod.generate_candidates("ente peru anup", topk=3)
                translit_status = "available"
            except translit_mod.TransliterationUnavailable as err:
                translit_status = f"unavailable: {err}"

            # Additional evaluations
            provenance_report = evaluate_provenance(docs, raw_results)
            metadata_report = evaluate_metadata_filtering(docs, selected_queries)
            dup_contra_report = evaluate_duplicates_and_contradictions(docs, selected_queries, raw_results)

            # Failure analysis (queries where nDCG@10 < 1.0 or Recall@10 < 1.0)
            failures = []
            for row in per_query_rows:
                if row["excluded_from_macro"]:
                    continue
                if row["recall_at_10"] < 1.0 or row["ndcg_at_10"] < 0.85:
                    qid = row["query_id"]
                    qobj = next(q for q in selected_queries if q["query_id"] == qid)
                    missed = [cid for cid, rel in qrels_map[qid].items() if rel > 0 and cid not in {r["chunk_id"] for r in raw_results[row["method"]][qid][:10]}]
                    top3 = [r["chunk_id"] for r in raw_results[row["method"]][qid][:3]]
                    failures.append({
                        "method": row["method"],
                        "query_id": qid,
                        "query_type": row["query_type"],
                        "query_language": row["query_language"],
                        "query": qobj["query"],
                        "recall_at_10": row["recall_at_10"],
                        "mrr": row["mrr"],
                        "ndcg_at_10": row["ndcg_at_10"],
                        "first_relevant_rank": row["first_relevant_rank"],
                        "missed_relevant_chunk_ids": missed,
                        "top3_retrieved_chunk_ids": top3,
                    })

            # Flatten raw results for CSV
            raw_flat = []
            for method, by_q in raw_results.items():
                for qid, rows in by_q.items():
                    for rank, r in enumerate(rows[:10], 1):
                        raw_flat.append({
                            "method": method,
                            "query_id": qid,
                            "rank": rank,
                            "chunk_id": r["chunk_id"],
                            "evidence_id": r["evidence_id"],
                            "case_id": r["case_id"],
                            "file_name": r["file_name"],
                            "score": r.get("final_score", r.get("score")),
                            "retrieval_method": r.get("retrieval_method", r.get("branch", method)),
                            "relevance_grade": qrels_map[qid].get(r["chunk_id"], 0),
                            "file_sha256": r["file_sha256"],
                        })

            # Write all outputs
            tag = f"{split}_v{version}"
            (BENCH_DIR / f"raw_results_{tag}.json").write_text(json.dumps({
                "dataset_id": manifest["dataset_id"],
                "split": split,
                "human_approved": human_approved,
                "generated_at": started_at,
                "hybrid_diagnostics": hybrid_diag,
                "results": raw_results,
            }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            _write_csv(BENCH_DIR / f"raw_results_{tag}.csv", raw_flat)

            (BENCH_DIR / f"per_query_metrics_{tag}.json").write_text(json.dumps(per_query_rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            _write_csv(BENCH_DIR / f"per_query_metrics_{tag}.csv", per_query_rows)

            (BENCH_DIR / f"overall_comparison_{tag}.json").write_text(json.dumps(overall_rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            _write_csv(BENCH_DIR / f"overall_comparison_{tag}.csv", overall_rows)

            (BENCH_DIR / f"per_language_comparison_{tag}.json").write_text(json.dumps(per_lang_rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            _write_csv(BENCH_DIR / f"per_language_comparison_{tag}.csv", per_lang_rows)

            (BENCH_DIR / f"per_category_comparison_{tag}.json").write_text(json.dumps(per_cat_rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            _write_csv(BENCH_DIR / f"per_category_comparison_{tag}.csv", per_cat_rows)

            (BENCH_DIR / f"per_query_type_comparison_{tag}.json").write_text(json.dumps(per_qtype_rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            _write_csv(BENCH_DIR / f"per_query_type_comparison_{tag}.csv", per_qtype_rows)

            (BENCH_DIR / f"ablation_results_{tag}.json").write_text(json.dumps({
                "split": split,
                "indicxlit_status": translit_status,
                "multilingual_e5_large_status": "unavailable: incomplete local model weights",
                "dev_tuned_weights": dev_tuned_weights,
                "rows": ablation_rows,
            }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            _write_csv(BENCH_DIR / f"ablation_results_{tag}.csv", ablation_rows)

            (BENCH_DIR / f"provenance_report_{tag}.json").write_text(json.dumps(provenance_report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            (BENCH_DIR / f"metadata_filtering_report_{tag}.json").write_text(json.dumps(metadata_report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            (BENCH_DIR / f"duplicate_and_contradiction_report_{tag}.json").write_text(json.dumps(dup_contra_report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            (BENCH_DIR / f"failure_analysis_{tag}.json").write_text(json.dumps(failures, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

            summary = {
                "dataset_id": manifest["dataset_id"],
                "version": version,
                "split": split,
                "human_approved": human_approved,
                "human_approved_count": human_approved_count,
                "scenario_disjointness": leakage,
                "started_at": started_at,
                "finished_at": datetime.now(timezone.utc).isoformat(),
                "environment": {
                    "python": sys.version.split()[0],
                    "embedding_model": dense_build["model"],
                    "embedding_revision": dense_build["revision"],
                    "embedding_dimensions": dense_build["dimensions"],
                    "index_type": dense_build["index_type"],
                    "normalization": dense_build["normalization"],
                    "rrf_k": hybrid_mod.RRF_K,
                    "indicxlit_status": translit_status,
                    "multilingual_e5_large_status": "unavailable: incomplete local model weights",
                },
                "indexing": {
                    **db_stats,
                    "lexical_seconds": lexical_seconds,
                    "bge_m3_seconds": dense_seconds,
                    "bge_vectors": dense_build["indexed_chunks"],
                    "rss_before_bytes": rss_before,
                    "rss_after_bytes": rss_after,
                    "rss_delta_bytes": rss_after - rss_before,
                },
                "overall": overall_rows,
                "provenance_contract_pass_rate": provenance_report["corpus_contract_validation"]["contract_pass_rate"],
                "case_filter_accuracy": metadata_report["case_filter_accuracy"],
                "failure_rows_count": len(failures),
            }
            (BENCH_DIR / f"evaluation_summary_{tag}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

            print(json.dumps(summary, ensure_ascii=False, indent=2))
            return 0
    finally:
        registry.DATABASE_PATH = old_db
        if old_idx is None:
            os.environ.pop("FORENSIQ_INDEX_DIR", None)
        else:
            os.environ["FORENSIQ_INDEX_DIR"] = old_idx


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate actual ForensIQ retrieval pipelines.")
    parser.add_argument("--split", choices=["development", "test", "all"], default="development")
    parser.add_argument("--version", default="1.0")
    parser.add_argument(
        "--allow-unapproved",
        action="store_true",
        help="Explicit override ONLY for internal dry-runs (never use for final paper numbers).",
    )
    args = parser.parse_args()
    return run_benchmark(args.split, allow_unapproved=args.allow_unapproved, version=args.version)


if __name__ == "__main__":
    raise SystemExit(main())
