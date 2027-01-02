"""Integration coverage for local FAISS persistence and optional encoders."""

import hashlib
import json
from pathlib import Path

import numpy as np
import pytest

from backend.evidence import evidence_registry as registry
from backend.retrieval import semantic
from backend.retrieval.semantic import RetrievalUnavailable


def _seed_chunks(tmp_path, monkeypatch):
    monkeypatch.setattr(registry, "DATABASE_PATH", tmp_path / "models.sqlite")
    registry.initialize_database()
    for name, text in (
        ("malayalam.txt", "മഴയത്ത് റോഡിൽ വാഹനാപകടം നടന്നു."),
        ("english.txt", "A vehicle collision happened on a wet road."),
        ("identifier.txt", "Case CASE-401 contains a bank transfer receipt."),
    ):
        source = tmp_path / name
        source.write_text(text, encoding="utf-8")
        registry.register_evidence(
            str(source), hashlib.sha256(source.read_bytes()).hexdigest(),
            {"extension": ".txt", "actual_extension": ".txt"}, {},
            {"extraction_status": "success", "content": text},
        )
    from backend.retrieval.lexical import ensure_chunks
    ensure_chunks()


def test_faiss_indexflatip_persistence_and_stable_chunk_mapping(tmp_path, monkeypatch):
    pytest.importorskip("faiss")
    _seed_chunks(tmp_path, monkeypatch)
    monkeypatch.setenv("FORENSIQ_INDEX_DIR", str(tmp_path / "indexes"))
    monkeypatch.setenv("FORENSIQ_BGE_M3_REVISION", "test-revision")
    vectors_by_text = {
        "മഴയത്ത് റോഡിൽ വാഹനാപകടം നടന്നു.": [1.0, 0.0],
        "A vehicle collision happened on a wet road.": [0.8, 0.2],
        "Case CASE-401 contains a bank transfer receipt.": [0.0, 1.0],
    }
    monkeypatch.setattr(semantic, "encode_documents", lambda texts, model_name: np.asarray([vectors_by_text[text] for text in texts], dtype=np.float32))
    monkeypatch.setattr(semantic, "encode_query", lambda query, model_name: np.asarray([[1.0, 0.0]], dtype=np.float32))

    built = semantic.rebuild_vector_index("bge-m3")
    assert built["indexed_chunks"] == 3
    assert built["dimensions"] == 2
    assert (tmp_path / "indexes" / "bge-m3" / "test-revision" / "vectors.faiss").is_file()
    results = semantic.search_dense("road accident", "bge-m3", limit=3)
    assert [row["chunk_text"] for row in results] == [
        "മഴയത്ത് റോഡിൽ വാഹനാപകടം നടന്നു.",
        "A vehicle collision happened on a wet road.",
        "Case CASE-401 contains a bank transfer receipt.",
    ]
    assert len({row["chunk_id"] for row in results}) == 3
    case = registry.create_case("Dense scope test")
    with registry.get_connection() as connection:
        connection.execute("UPDATE evidence SET case_id=? WHERE file_name='english.txt'", (case["case_id"],))
    semantic.rebuild_vector_index("bge-m3")
    scoped = semantic.search_dense("road accident", "bge-m3", limit=1, case_id=case["case_id"])
    assert len(scoped) == 1 and scoped[0]["file_name"] == "english.txt"
    assert scoped[0]["case_id"] == case["case_id"]
    metadata_path = tmp_path / "indexes" / "bge-m3" / "test-revision" / "index.json"
    index_path = tmp_path / "indexes" / "bge-m3" / "test-revision" / "vectors.faiss"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    assert metadata["index_type"] == "IndexFlatIP"
    assert metadata["vector_count"] == 3
    assert metadata["normalization"] == "l2-float32-v1"
    index_path.write_bytes(b"corrupt FAISS bytes")
    with pytest.raises(RetrievalUnavailable, match="hash mismatch"):
        semantic.search_dense("road accident", "bge-m3", limit=3)


def test_bge_actual_embeddings_faiss_semantic_search_and_provenance(tmp_path, monkeypatch):
    pytest.importorskip("faiss")
    _seed_chunks(tmp_path, monkeypatch)
    monkeypatch.setenv("FORENSIQ_BGE_M3_PATH", str((Path.cwd() / "models" / "bge-m3").resolve()))
    monkeypatch.setenv("FORENSIQ_INDEX_DIR", str(tmp_path / "bge-index"))
    monkeypatch.setenv("FORENSIQ_BGE_M3_REVISION", "5617a9f61b028005a4858fdac845db406aefb181")
    try:
        built = semantic.rebuild_vector_index("bge-m3")
        results = semantic.search_dense("vehicle collision on a wet road", "bge-m3", limit=3)
    except RetrievalUnavailable as error:
        pytest.skip(f"BGE-M3 real inference unavailable in this environment: {error}")
    assert built["dimensions"] == 1024
    assert built["indexed_chunks"] == 3
    assert results
    assert results[0]["chunk_text"] in {
        "മഴയത്ത് റോഡിൽ വാഹനാപകടം നടന്നു.",
        "A vehicle collision happened on a wet road.",
    }
    assert results[0]["evidence_id"]
    assert results[0]["file_sha256"]
    assert results[0]["source_reference"]
    assert results[0]["chunk_id"]


def test_incomplete_model_directory_is_rejected_before_loading(tmp_path, monkeypatch):
    incomplete = tmp_path / "incomplete-model"
    incomplete.mkdir()
    monkeypatch.setattr(semantic, "_MODELS", {})
    monkeypatch.setenv("FORENSIQ_BGE_M3_PATH", str(incomplete))
    with pytest.raises(RetrievalUnavailable, match="weights are missing or incomplete"):
        semantic.load_embedder("bge-m3")


def test_stale_index_rejected_after_chunk_text_changes(tmp_path, monkeypatch):
    pytest.importorskip("faiss")
    _seed_chunks(tmp_path, monkeypatch)
    monkeypatch.setenv("FORENSIQ_INDEX_DIR", str(tmp_path / "stale-index"))
    monkeypatch.setenv("FORENSIQ_BGE_M3_REVISION", "test-revision")
    monkeypatch.setattr(semantic, "encode_documents", lambda texts, model_name: np.eye(len(texts), dtype=np.float32))
    monkeypatch.setattr(semantic, "encode_query", lambda query, model_name: np.asarray([[1.0, 0.0, 0.0]], dtype=np.float32))
    semantic.rebuild_vector_index("bge-m3")
    with registry.get_connection() as connection:
        connection.execute("UPDATE chunks SET chunk_text=chunk_text || ' edited' WHERE chunk_text LIKE '%vehicle collision%'")
    with pytest.raises(RetrievalUnavailable, match="Dense index is stale"):
        semantic.search_dense("wet road", "bge-m3", limit=3)


@pytest.mark.parametrize("model_name", ["bge-m3", "multilingual-e5-large"])
def test_local_model_embedding_and_semantic_search_when_provisioned(model_name):
    """Exercise genuine model inference when complete weights are installed."""
    try:
        document_vectors = semantic.encode_documents(["മഴയത്ത് റോഡിൽ വാഹനാപകടം നടന്നു.", "bank transfer receipt"], model_name)
        query_vector = semantic.encode_query("വാഹന അപകടം", model_name)
    except RetrievalUnavailable as error:
        pytest.skip(str(error))
    assert document_vectors.shape[0] == 2
    assert query_vector.shape[0] == 1
    assert document_vectors.shape[1] == query_vector.shape[1]
    assert np.isfinite(document_vectors).all() and np.isfinite(query_vector).all()
    assert np.linalg.norm(document_vectors, axis=1) == pytest.approx([1.0, 1.0], abs=1e-5)

