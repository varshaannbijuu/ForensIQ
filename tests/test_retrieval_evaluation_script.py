"""Automated tests for ForensIQ benchmark v1.0 validation and metric logic."""

from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.evidence import evidence_registry as registry
from backend.retrieval import hybrid as hybrid_mod
from backend.retrieval import lexical as lexical_mod
from scripts import evaluate_retrieval_dataset as eval_script

BENCH_DIR = ROOT / "research" / "retrieval_evaluation"


def test_graded_query_metrics_exact_ndcg_recall_mrr():
    # Relevant: a=3, b=2, c=1; non-relevant: d=0, x=0
    ranked = ["x", "b", "c", "a", "d"]
    qrels = {"a": 3, "b": 2, "c": 1, "d": 0}
    m = eval_script.graded_query_metrics(ranked, qrels, k=10)
    assert not m["excluded_from_macro"]
    assert m["num_relevant"] == 3
    assert m["num_strong_relevant"] == 2
    assert m["recall_at_5"] == pytest.approx(1.0)
    assert m["recall_at_10"] == pytest.approx(1.0)
    assert m["strong_recall_at_5"] == pytest.approx(1.0)
    assert m["mrr"] == pytest.approx(0.5)
    assert m["first_relevant_rank"] == 2
    dcg = (2**2 - 1) / math.log2(3) + (2**1 - 1) / math.log2(4) + (2**3 - 1) / math.log2(5)
    idcg = (2**3 - 1) / math.log2(2) + (2**2 - 1) / math.log2(3) + (2**1 - 1) / math.log2(4)
    assert m["ndcg_at_10"] == pytest.approx(dcg / idcg)


def test_graded_query_metrics_handles_zero_relevant_and_duplicates():
    zero = eval_script.graded_query_metrics(["c1", "c2"], {"c1": 0, "c2": 0})
    assert zero["excluded_from_macro"] is True
    assert zero["recall_at_5"] is None
    assert zero["ndcg_at_10"] is None

    dup = eval_script.graded_query_metrics(["c1", "c1", "c2"], {"c1": 1, "c2": 3})
    assert dup["num_relevant"] == 2
    assert dup["recall_at_5"] == pytest.approx(1.0)
    assert dup["mrr"] == pytest.approx(1.0)

    agg = eval_script.macro_average([zero, dup])
    assert agg["query_count"] == 1
    assert agg["excluded_count"] == 1
    assert agg["mrr"] == pytest.approx(1.0)


def test_custom_rrf_matches_forensiq_hybrid_fuse():
    bm25 = [
        {"chunk_id": "c1", "rank": 1, "score": 5.0},
        {"chunk_id": "c2", "rank": 2, "score": 3.0},
    ]
    dense = [
        {"chunk_id": "c2", "rank": 1, "score": 0.9},
        {"chunk_id": "c3", "rank": 2, "score": 0.7},
    ]
    official = hybrid_mod._fuse({"bm25_original": bm25, "dense": dense}, "rrf")
    custom = eval_script.fuse_rrf_custom({"bm25_original": bm25, "dense": dense}, rrf_k=hybrid_mod.RRF_K, id_boost=1000.0)
    assert [r["chunk_id"] for r in official] == [r["chunk_id"] for r in custom]
    for a, b in zip(official, custom):
        assert a["final_score"] == pytest.approx(b["final_score"])


def test_benchmark_v1_manifest_invariants_and_no_scenario_leakage():
    docs, manifest, queries_payload, qrels_payload = eval_script.load_benchmark(BENCH_DIR, "1.0")
    assert manifest["document_count"] == 100
    assert manifest["case_count"] == 10
    assert manifest["documents_per_case"] == 10
    assert len(docs) == 100
    assert len({d["sha256"] for d in docs}) == 100
    assert queries_payload["development_count"] == 25
    assert queries_payload["test_count"] == 25

    leakage = eval_script.check_scenario_disjointness(queries_payload["queries"], qrels_payload["qrels"])
    assert leakage["disjoint"] is True
    assert leakage["case_overlap"] == []
    assert leakage["scenario_overlap"] == []

    # Injecting a leaked case must be caught
    bad_qrels = list(qrels_payload["qrels"]) + [
        {**qrels_payload["qrels"][0], "query_id": "test-01"}
    ]
    assert eval_script.check_scenario_disjointness(queries_payload["queries"], bad_qrels)["disjoint"] is False


def test_heldout_gate_refuses_unapproved_qrels():
    qrels_payload = json.loads((BENCH_DIR / "qrels_v1.0.json").read_text(encoding="utf-8"))
    if qrels_payload.get("human_approved"):
        pytest.skip("Qrels already human-approved; gate only blocks unapproved runs.")
    rc = eval_script.run_benchmark("test", allow_unapproved=False, version="1.0")
    assert rc == 2


def test_bm25_raw_no_norm_ablation_isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(registry, "DATABASE_PATH", tmp_path / "ablation.sqlite")
    registry.initialize_database()
    src = tmp_path / "sample.txt"
    text = "Evidence seal SEAL-999 intact on 2027-01-01."
    src.write_text(text, encoding="utf-8")
    registry.register_evidence(
        str(src), hashlib.sha256(src.read_bytes()).hexdigest(),
        {"extension": ".txt", "actual_extension": ".txt"}, {},
        {"extraction_status": "success", "content": text},
        case_id=None,
    )
    lexical_mod.rebuild_lexical_indexes()
    hits = eval_script.search_bm25_raw_no_norm("SEAL-999", limit=5, case_id=None, all_cases=True)
    assert len(hits) == 1
    assert hits[0]["branch"] == "bm25_raw"


def test_setup_isolated_db_preserves_exact_manifest_sha256(tmp_path, monkeypatch):
    docs, _, _, _ = eval_script.load_benchmark(BENCH_DIR, "1.0")
    old_db = registry.DATABASE_PATH
    try:
        eval_script.setup_isolated_db(docs, tmp_path)
        with registry.get_connection() as conn:
            for d in docs[:10]:
                row = conn.execute("SELECT sha256 FROM evidence WHERE evidence_id = ?", (d["evidence_id"],)).fetchone()
                assert row["sha256"] == d["sha256"], f"SHA-256 mismatch for {d['evidence_id']}"
    finally:
        registry.DATABASE_PATH = old_db
