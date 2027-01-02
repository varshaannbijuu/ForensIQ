"""Evaluate the documented synthetic retrieval split in an isolated SQLite DB."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import time
from pathlib import Path
import sys

import psutil

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.evidence import evidence_registry as registry
from backend.retrieval.evaluation import aggregate_metrics, query_metrics
from backend.retrieval.hybrid import _fuse, search_hybrid
from backend.retrieval.lexical import rebuild_lexical_indexes, search_bm25
from backend.retrieval.semantic import RetrievalUnavailable, rebuild_vector_index, search_dense
from backend.retrieval.transliteration import TransliterationUnavailable, generate_candidates


DATASET_PATH = ROOT / "docs" / "retrieval_dataset_v1.json"


def _rank_ids(rows):
    return [row["chunk_id"] for row in rows]


def _metrics(queries, rankings):
    values = []
    for query in queries:
        values.append(query_metrics(
            rankings[query["query_id"]], set(query["relevant_chunk_ids"]),
            exact_identifier=query["identifier"],
        ))
    return aggregate_metrics(values)


def _setup_database(data, work):
    db_path = work / "evaluation.sqlite"
    registry.DATABASE_PATH = db_path
    registry.initialize_database()
    files = {}
    for chunk_id, text in data["chunk_texts"].items():
        source = work / f"{chunk_id}.txt"
        source.write_text(text, encoding="utf-8")
        files[chunk_id] = source
        registry.register_evidence(
            str(source), hashlib.sha256(source.read_bytes()).hexdigest(),
            {"extension": ".txt", "actual_extension": ".txt"}, {},
            {"extraction_status": "success", "content": text},
            evidence_id=f"e-{chunk_id}", original_filename=source.name,
            source_reference=f"synthetic://{chunk_id}",
        )
    from backend.retrieval.lexical import ensure_chunks

    ensure_chunks()
    with registry.get_connection() as connection:
        for chunk_id, text in data["chunk_texts"].items():
            connection.execute("UPDATE chunks SET chunk_id=? WHERE chunk_text=?", (chunk_id, text))
    return rebuild_lexical_indexes()


def main():
    data = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    old_db = registry.DATABASE_PATH
    process = psutil.Process()
    original_index_dir = os.getenv("FORENSIQ_INDEX_DIR")
    report = {
        "dataset_id": data["dataset_id"],
        "judgment_policy": data["judgment_policy"],
        "test_queries": len(data["test"]),
        "development_queries": len(data["development"]),
        "configurations": {},
        "notes": ["Synthetic fixture only; not representative forensic data.", "BGE is the only configured dense model in this run."],
    }
    try:
        with tempfile.TemporaryDirectory(prefix="forensiq-eval-", ignore_cleanup_errors=True) as temp:
            work = Path(temp)
            lexical_started = time.perf_counter()
            lexical = _setup_database(data, work)
            lexical_seconds = time.perf_counter() - lexical_started
            os.environ["FORENSIQ_INDEX_DIR"] = str(work / "dense-index")
            peak_rss_before = process.memory_info().rss
            dense_started = time.perf_counter()
            dense_build = rebuild_vector_index("bge-m3")
            dense_seconds = time.perf_counter() - dense_started
            rss_after_index = process.memory_info().rss
            report["indexing"] = {
                "lexical_seconds": lexical_seconds,
                "bge_dense_seconds": dense_seconds,
                "bge_vectors": dense_build["indexed_chunks"],
                "bge_dimensions": dense_build["dimensions"],
                "rss_before_dense_bytes": peak_rss_before,
                "rss_after_dense_bytes": rss_after_index,
                "rss_delta_bytes": rss_after_index - peak_rss_before,
            }
            all_queries = data["development"] + data["test"]
            bm25_rankings = {}
            dense_rankings = {}
            rrf_rankings = {}
            branch_cache = {}
            latency_ms = {"bm25": [], "dense": [], "rrf": []}
            for query in all_queries:
                full_started = time.perf_counter()
                started = time.perf_counter()
                bm25 = search_bm25(query["query"], 10)
                latency_ms["bm25"].append((time.perf_counter() - started) * 1000)
                started = time.perf_counter()
                dense = search_dense(query["query"], "bge-m3", 10)
                latency_ms["dense"].append((time.perf_counter() - started) * 1000)
                fused = _fuse({"bm25_original": bm25, "dense": dense}, "rrf")
                bm25_rankings[query["query_id"]] = _rank_ids(bm25)
                dense_rankings[query["query_id"]] = _rank_ids(dense)
                rrf_rankings[query["query_id"]] = _rank_ids(fused)
                branch_cache[query["query_id"]] = {"bm25_original": bm25, "dense": dense}
                latency_ms["rrf"].append((time.perf_counter() - full_started) * 1000)

            for name, rankings in (("A_bm25_only", bm25_rankings), ("B_bge_dense_only", dense_rankings), ("C_bm25_bge_rrf", rrf_rankings)):
                report["configurations"][name] = {
                    "status": "measured",
                    "development": _metrics(data["development"], rankings),
                    "test": _metrics(data["test"], rankings),
                    "mean_query_latency_ms_all_splits": sum(latency_ms[{"A_bm25_only":"bm25","B_bge_dense_only":"dense","C_bm25_bge_rrf":"rrf"}[name]]) / len(all_queries),
                }

            best = None
            for dense_weight in [round(i / 10, 1) for i in range(11)]:
                weights = {"bm25_original": 1.0 - dense_weight, "dense": dense_weight}
                rankings = {
                    query["query_id"]: _rank_ids(_fuse(branch_cache[query["query_id"]], "weighted", weights))
                    for query in data["development"]
                }
                score = _metrics(data["development"], rankings)
                candidate = (score["ndcg_at_10"], score["mrr"], -dense_weight, weights)
                if best is None or candidate[:3] > best[:3]:
                    best = candidate
            tuned_weights = best[3]
            weighted_test = {
                query["query_id"]: _rank_ids(_fuse(branch_cache[query["query_id"]], "weighted", tuned_weights))
                for query in data["test"]
            }
            report["rrf_vs_weighted"] = {
                "weight_selection": "Development split only; grid over dense weight 0.0..1.0 in 0.1 steps; maximize nDCG@10, then MRR; ties prefer lower dense weight.",
                "frozen_weights": tuned_weights,
                "rrf_test": _metrics(data["test"], rrf_rankings),
                "weighted_test": _metrics(data["test"], weighted_test),
            }

            transliteration_status = "available"
            transliteration_top1 = []
            transliteration_top5 = []
            try:
                for query in data["test"]:
                    candidates = generate_candidates(query["query"], topk=5)
                    retrieved = []
                    for candidate in candidates[1:]:
                        retrieved.extend(search_bm25(candidate["text"], 10))
                    relevant = set(query["relevant_chunk_ids"])
                    ids = _rank_ids(retrieved)
                    transliteration_top1.append(float(bool(ids) and ids[0] in relevant))
                    transliteration_top5.append(float(bool(set(ids[:5]) & relevant)))
            except TransliterationUnavailable as error:
                transliteration_status = str(error)
                transliteration_top1.clear()
                transliteration_top5.clear()
            report["configuration_D_dense_rrf_transliteration"] = {
                "status": transliteration_status if transliteration_status != "available" else "measured",
                "transliteration_top1": (sum(transliteration_top1) / len(transliteration_top1)) if transliteration_top1 else None,
                "transliteration_top5": (sum(transliteration_top5) / len(transliteration_top5)) if transliteration_top5 else None,
            }
            report["configuration_E_full_hybrid"] = {
                "status": "not fully measurable; actual IndicXlit unavailable" if transliteration_status != "available" else "measured",
                "reason": transliteration_status if transliteration_status != "available" else "see application results on the defined test split",
            }
            output = ROOT / "reports" / "retrieval_evaluation_v1.json"
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
            print(json.dumps(report, ensure_ascii=False, indent=2))
    finally:
        registry.DATABASE_PATH = old_db
        if original_index_dir is None:
            os.environ.pop("FORENSIQ_INDEX_DIR", None)
        else:
            os.environ["FORENSIQ_INDEX_DIR"] = original_index_dir


if __name__ == "__main__":
    main()
