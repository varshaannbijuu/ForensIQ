import hashlib
import math

import pytest

from backend.evidence import evidence_registry as registry
from backend.retrieval.lexical import (
    ensure_chunks,
    normalize_text,
    rebuild_lexical_indexes,
    search_bm25,
    search_lexical,
    search_trigram,
)
from backend.retrieval.hybrid import search_hybrid
from backend.retrieval.transliteration import TransliterationUnavailable
from backend.retrieval.query import classify_query
from backend.retrieval import semantic
from backend.retrieval.semantic import RetrievalUnavailable, load_embedder, rebuild_vector_index
from backend.retrieval.transliteration import edit_distance, generate_candidates, similarity
from backend.retrieval import transliteration
from backend.retrieval.hybrid import _fuse
from backend.retrieval.evaluation import aggregate_metrics, query_metrics


def setup_index(tmp_path, monkeypatch):
    monkeypatch.setenv("FORENSIQ_INDEX_DIR", str(tmp_path / "no-dense-index"))
    monkeypatch.setenv("FORENSIQ_BGE_M3_PATH", str(tmp_path / "no-lexical-test-model"))
    monkeypatch.setattr(semantic, "_MODELS", {})
    db = tmp_path / "retrieval.sqlite"
    monkeypatch.setattr(registry, "DATABASE_PATH", db)
    registry.initialize_database()
    items = [
        ("mail.txt", "Email from alice@example.test mentions phone +1-555-0100 and case CASE-2027-14."),
        ("malayalam.txt", "അനൂപ് കൊച്ചിയിൽ പണം നൽകി എന്ന സന്ദേശം ലഭിച്ചു."),
        ("mixed.txt", "ente peru anup aanu; കൊച്ചിയിൽ കണ്ടു."),
        ("identifier.txt", "SHA256 abcdef0123456789abcdef0123456789abcdef0123456789abcdef0123456789"),
    ]
    for name, content in items:
        path = tmp_path / name
        path.write_text(content, encoding="utf-8")
        registry.register_evidence(
            str(path), hashlib.sha256(path.read_bytes()).hexdigest(),
            {"extension": ".txt", "actual_extension": ".txt"}, {},
            {"extraction_status": "success", "content": content},
        )
    return db


def test_unicode_normalization_preserves_malayalam_and_identifiers():
    assert normalize_text("  ALICe@Example.test\u00a0—\tമലയാളം  ") == "alice@example.test - മലയാളം"
    assert normalize_text("മലയാളം") == normalize_text("മലയാളം".encode().decode())


def test_fts_bm25_trigram_rebuild_and_provenance(tmp_path, monkeypatch):
    setup_index(tmp_path, monkeypatch)
    assert ensure_chunks() > 0
    rebuilt = rebuild_lexical_indexes()
    assert rebuilt["indexed_chunks"] == 4
    email_hits = search_bm25("alice@example.test")
    assert email_hits and email_hits[0]["file_name"] == "mail.txt"
    assert email_hits[0]["file_sha256"]
    assert email_hits[0]["chunk_id"] and email_hits[0]["evidence_id"]
    assert search_bm25("കൊച്ചിയിൽ")
    assert search_bm25("CASE-2027-14")[0]["file_name"] == "mail.txt"
    assert search_trigram("anup")
    assert search_trigram("കൊച്ചി")
    assert search_trigram("ab") == []
    branches = search_lexical("anup")
    assert branches["bm25"] and branches["query"] == "anup"
    assert rebuild_lexical_indexes()["indexed_chunks"] == 4


def test_lexical_query_validation_and_empty_search(tmp_path, monkeypatch):
    setup_index(tmp_path, monkeypatch)
    rebuild_lexical_indexes()
    assert search_bm25("  ") == []
    with pytest.raises(ValueError):
        search_bm25("x" * 501)
    with pytest.raises(ValueError):
        search_trigram("query", 51)


def test_query_classes_identifier_priority_and_edit_distance():
    assert classify_query("CASE-2027-14")["query_class"] == "IDENTIFIER"
    assert classify_query("ente peru anup aanu")["query_class"] == "MANGLISH_CODEMIXED"
    assert classify_query("അനൂപ് എവിടെ")["query_class"] == "NATIVE_MALAYALAM"
    assert classify_query("location of device transfer")["query_class"] == "ENGLISH_CONCEPTUAL"
    assert edit_distance("phone", "phonee") == 1
    assert similarity("malayalam", "malayalam") == 1.0
    assert generate_candidates("+91-9876543210")[0]["text"] == "+91-9876543210"


def test_hybrid_exact_identifier_boost_and_missing_optional_models(tmp_path, monkeypatch):
    setup_index(tmp_path, monkeypatch)
    monkeypatch.setattr(semantic, "_MODELS", {})
    monkeypatch.setenv("FORENSIQ_BGE_M3_PATH", str(tmp_path / "not-downloaded"))
    monkeypatch.setenv("FORENSIQ_INDEX_DIR", str(tmp_path / "empty-index"))
    rebuild_lexical_indexes()
    result = search_hybrid("CASE-2027-14", limit=5)
    assert result["classification"]["query_class"] == "IDENTIFIER"
    assert result["results"][0]["file_name"] == "mail.txt"
    assert "identifier_exact" in result["results"][0]["branch_ranks"]
    assert result["branches"]["dense"].startswith(("FAISS is required", "Dense index is missing"))
    with pytest.raises(RetrievalUnavailable):
        rebuild_vector_index()
    monkeypatch.setenv("FORENSIQ_BGE_M3_PATH", str(tmp_path / "not-downloaded"))
    with pytest.raises(RetrievalUnavailable, match="Local model directory is missing"):
        load_embedder()


def test_indicxlit_adapter_candidate_contract_and_identifier_shield(monkeypatch):
    class FakeIndicXlit:
        def translit_word(self, word, *, lang_code, topk):
            assert lang_code == "ml" and topk > 1
            return {"ml": ["അനൂപ്", "അനുപ്പ്"]} if word == "anup" else {"ml": ["എന്റെ"]}

    monkeypatch.setattr(transliteration, "_ENGINE", FakeIndicXlit())
    output = transliteration.generate_candidates("ente anup +91-9876543210")
    assert output[0]["kind"] == "original"
    assert any("അനൂപ്" in row["text"] for row in output)
    assert all("+91-9876543210" in row["text"] for row in output)
    assert all(row["score"] is None for row in output[1:])


def test_weighted_fusion_uses_explicit_branch_weights():
    bm25 = [{"chunk_id": "a", "file_name": "a", "rank": 1, "score": 2.0}]
    trigram = [{"chunk_id": "b", "file_name": "b", "rank": 1, "score": 0.25}]
    ranked = _fuse({"bm25": bm25, "trigram": trigram}, "weighted", {"bm25": 0.8, "trigram": 0.2})
    assert ranked[0]["chunk_id"] == "a"
    assert ranked[0]["final_score"] == pytest.approx(0.8)


def test_manglish_edit_distance_fallback_when_indicxlit_unavailable(tmp_path, monkeypatch):
    setup_index(tmp_path, monkeypatch)
    rebuild_lexical_indexes()
    def unavailable():
        raise TransliterationUnavailable("test model missing")
    monkeypatch.setattr(transliteration, "_engine", unavailable)
    result = search_hybrid("ente peruu")
    assert result["branches"]["transliteration_bm25"] == "test model missing"
    assert result["branches"]["fuzzy_edit_distance"] == "available"
    assert any(row["branch_ranks"].get("fuzzy_edit_distance") for row in result["results"])


def test_retrieval_evaluation_metrics_are_reproducible():
    metrics = query_metrics(["irrelevant", "wanted", "also-wanted"], {"wanted", "also-wanted"}, exact_identifier=True)
    expected_ndcg = (1 / math.log2(3) + 1 / math.log2(4)) / (1 + 1 / math.log2(3))
    assert metrics == pytest.approx({
        "recall_at_5": 1.0, "recall_at_10": 1.0, "mrr": 0.5,
        "ndcg_at_10": expected_ndcg, "identifier_recall_at_1": 0.0,
    })
    assert aggregate_metrics([metrics])["mrr"] == 0.5
