import hashlib
import json

import numpy as np
import pytest

from backend.api import main
from backend.evidence import evidence_registry as registry
from backend.retrieval import semantic
from backend.retrieval.lexical import rebuild_lexical_indexes, search_bm25
from backend.retrieval.semantic import RetrievalUnavailable


def _record(tmp_path, case_id, name, text, *, folder_id=None, relative_path=None):
    source = tmp_path / name.replace("/", "_")
    source.parent.mkdir(parents=True, exist_ok=True)
    source.write_text(text, encoding="utf-8")
    return registry.register_evidence(
        str(source), hashlib.sha256(source.read_bytes()).hexdigest(),
        {"extension": ".txt", "actual_extension": ".txt"}, {},
        {"extraction_status": "success", "content": text},
        case_id=case_id, folder_id=folder_id,
        folder_name="Complete Folder" if folder_id else None,
        folder_source_reference=str(tmp_path / "folder-root") if folder_id else None,
        relative_path=relative_path,
    ), source


def _setup(tmp_path, monkeypatch):
    db = tmp_path / "deletion.sqlite"
    monkeypatch.setattr(registry, "DATABASE_PATH", db)
    monkeypatch.setattr(main, "UPLOAD_DIR", tmp_path / "managed")
    monkeypatch.setenv("FORENSIQ_INDEX_DIR", str(tmp_path / "indexes"))
    monkeypatch.setenv("FORENSIQ_BGE_M3_REVISION", "deletion-test")
    registry.initialize_database()
    case = registry.create_case("Retained case")
    return db, case["case_id"]


def _fake_vectors(monkeypatch):
    def documents(texts, _model):
        values = {"folder first unique": [1.0, 0.0], "nested second unique": [0.8, 0.2], "outside surviving unique": [0.0, 1.0]}
        return np.asarray([values.get(text, [1.0, 0.0]) for text in texts], dtype=np.float32)
    monkeypatch.setattr(semantic, "encode_documents", documents)
    monkeypatch.setattr(semantic, "encode_query", lambda _query, _model: np.asarray([[1.0, 0.0]], dtype=np.float32))


def test_folder_delete_is_whole_recursive_and_cleans_all_indexes(tmp_path, monkeypatch):
    _db, case_id = _setup(tmp_path, monkeypatch)
    _fake_vectors(monkeypatch)
    folder_id = "folder-test-1"
    first, source_first = _record(tmp_path, case_id, "first.txt", "folder first unique", folder_id=folder_id, relative_path="First.txt")
    second, source_second = _record(tmp_path, case_id, "second.txt", "nested second unique", folder_id=folder_id, relative_path="nested/deep/Second.txt")
    outside, source_outside = _record(tmp_path, case_id, "outside.txt", "outside surviving unique")
    rebuild_lexical_indexes()
    semantic.rebuild_vector_index()

    preview = main.get_evidence_folder_endpoint(folder_id)
    assert preview["evidence_count"] == 2
    with pytest.raises(main.HTTPException) as cancelled:
        main.delete_folder_endpoint(folder_id, {"confirm": "wrong"})
    assert cancelled.value.status_code == 422
    assert registry.get_evidence(first) and registry.get_evidence(second)

    deleted = main.delete_folder_endpoint(folder_id, {"confirm": f"DELETE FOLDER {folder_id} (2)"})
    assert deleted["status"] == "completed" and deleted["deleted_count"] == 2
    assert registry.get_evidence(first) is None and registry.get_evidence(second) is None
    assert registry.get_evidence(outside) is not None
    assert registry.get_chunks(first) == [] and registry.get_chunks(second) == []
    assert search_bm25("folder first", all_cases=True) == []
    assert search_bm25("nested second", all_cases=True) == []
    dense = semantic.search_dense("folder first unique", limit=10, all_cases=True)
    assert [item["evidence_id"] for item in dense] == [outside]
    assert source_first.read_text(encoding="utf-8") == "folder first unique"
    assert source_second.read_text(encoding="utf-8") == "nested second unique"
    assert source_outside.exists()
    events = registry.get_audit_logs()
    event = next(item for item in events if item["action"] == "folder_evidence_deleted")
    details = json.loads(event["details"])
    assert {item["evidence_id"] for item in details["evidence"]} == {first, second}
    assert all(item["sha256"] for item in details["evidence"])
    assert registry.get_audit_logs(first)


def test_clear_all_preserves_cases_config_and_audit_history(tmp_path, monkeypatch):
    _db, case_id = _setup(tmp_path, monkeypatch)
    _fake_vectors(monkeypatch)
    evidence_id, source = _record(tmp_path, case_id, "one.txt", "clear all marker")
    rebuild_lexical_indexes()
    semantic.rebuild_vector_index()
    with registry.get_connection() as connection:
        connection.execute("CREATE TABLE app_configuration(key TEXT PRIMARY KEY,value TEXT NOT NULL)")
        connection.execute("INSERT INTO app_configuration VALUES ('theme','dark')")

    with pytest.raises(main.HTTPException) as cancelled:
        main.clear_all_evidence_endpoint({"confirm": "CLEAR ALL EVIDENCE (0)"})
    assert cancelled.value.status_code == 422
    result = main.clear_all_evidence_endpoint({"confirm": "CLEAR ALL EVIDENCE (1)"})
    assert result["deleted_count"] == 1
    assert registry.get_evidence(evidence_id) is None and source.exists()
    assert registry.list_cases()[0]["case_id"] == case_id
    with registry.get_connection() as connection:
        assert connection.execute("SELECT value FROM app_configuration WHERE key='theme'").fetchone()[0] == "dark"
        assert connection.execute("SELECT COUNT(*) FROM chunks").fetchone()[0] == 0
        assert connection.execute("SELECT COUNT(*) FROM extractions").fetchone()[0] == 0
        assert connection.execute("SELECT COUNT(*) FROM retrieval_documents").fetchone()[0] == 0
    assert any(item["action"] == "all_evidence_cleared" for item in registry.get_audit_logs())
    with pytest.raises(RetrievalUnavailable, match="Dense index is missing"):
        semantic.search_dense("clear all marker", limit=5, all_cases=True)


def test_index_repair_failure_is_not_reported_as_success_and_blocks_dense_search(tmp_path, monkeypatch):
    _db, case_id = _setup(tmp_path, monkeypatch)
    _fake_vectors(monkeypatch)
    evidence_id, _source = _record(tmp_path, case_id, "repair.txt", "repair marker")
    rebuild_lexical_indexes()
    semantic.rebuild_vector_index()
    monkeypatch.setattr(main, "rebuild_vector_index", lambda _model: (_ for _ in ()).throw(RuntimeError("test rebuild failure")))

    with pytest.raises(main.HTTPException) as failure:
        main.delete_single_evidence_endpoint(evidence_id, {"confirm": f"DELETE EVIDENCE {evidence_id}"})
    assert failure.value.status_code == 503
    assert registry.get_evidence(evidence_id) is None
    with pytest.raises(RetrievalUnavailable, match="rebuild failed"):
        semantic.search_dense("repair marker", limit=5, all_cases=True)
    assert any(item["action"] == "evidence_deleted" for item in registry.get_audit_logs())


def test_folder_deletion_ui_has_no_per_file_delete_action():
    from pathlib import Path

    source = (Path(__file__).resolve().parents[1] / "frontend" / "src" / "App.jsx").read_text(encoding="utf-8")
    folder_listing = source.split("folderEvidence.map", 1)[1]
    assert "Delete entire folder" in source
    assert "Delete document" not in folder_listing
