import hashlib
import asyncio
import io
import json
import socket
import sqlite3
import threading
import time
import urllib.error
import urllib.request

import pytest
from starlette.datastructures import UploadFile
import uvicorn

from backend.evidence import evidence_registry as registry
from backend.api import main
from backend.schemas import EvidenceChunkContract


class LocalHttpApp:
    """Run the ASGI app over loopback and use urllib as a real HTTP client."""

    def __init__(self, app):
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=self.port, log_level="error"))
        self.thread = threading.Thread(target=self.server.run, daemon=True)

    def __enter__(self):
        self.thread.start()
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if self.server.started:
                return self
            if not self.thread.is_alive():
                raise RuntimeError("Uvicorn exited before becoming ready")
            time.sleep(0.05)
        self.server.should_exit = True
        raise TimeoutError("Uvicorn did not start")

    def __exit__(self, *_args):
        self.server.should_exit = True
        self.thread.join(timeout=10)

    def request(self, method, path, *, body=None, headers=None, expected=200):
        request = urllib.request.Request(self.base_url + path, data=body, headers=headers or {}, method=method)
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                status, payload = response.status, response.read()
        except urllib.error.HTTPError as error:
            status, payload = error.code, error.read()
        assert status == expected, f"{method} {path}: expected {expected}, got {status}: {payload!r}"
        return json.loads(payload) if payload else None

    def json(self, method, path, value=None, *, expected=200):
        body = None if value is None else json.dumps(value).encode()
        headers = {} if body is None else {"Content-Type": "application/json"}
        return self.request(method, path, body=body, headers=headers, expected=expected)

    def upload(self, filename, content, case_id=None):
        boundary = "forensiq-test-boundary"
        parts = [
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{filename}\"\r\nContent-Type: text/plain\r\n\r\n".encode(),
            content,
            b"\r\n",
        ]
        if case_id:
            parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"case_id\"\r\n\r\n{case_id}\r\n".encode())
        parts.append(f"--{boundary}--\r\n".encode())
        return self.request("POST", "/api/upload", body=b"".join(parts), headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})


@pytest.fixture
def live_api(tmp_path, monkeypatch):
    db = tmp_path / "http.sqlite"
    uploads = tmp_path / "http-incoming"
    monkeypatch.setattr(registry, "DATABASE_PATH", db)
    monkeypatch.setattr(main, "UPLOAD_DIR", uploads)
    # HTTP contract tests keep dense inference out of the API thread; model
    # lifecycle is covered separately in test_retrieval_models.py.
    monkeypatch.setenv("FORENSIQ_BGE_M3_PATH", str(tmp_path / "no-http-test-model"))
    monkeypatch.setenv("FORENSIQ_INDEX_DIR", str(tmp_path / "no-http-test-index"))
    from backend.retrieval import semantic
    monkeypatch.setattr(semantic, "_MODELS", {})
    with LocalHttpApp(main.app) as client:
        yield client, db, uploads


def make_evidence(tmp_path, db_path, *, case_id=None):
    source = tmp_path / "sample.txt"
    source.write_text("മലയാളം call 123", encoding="utf-8")
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    identifier = registry.register_evidence(
        str(source), digest,
        {"extension": ".txt", "actual_extension": ".txt"},
        {"file_size_bytes": source.stat().st_size},
        {"extraction_status": "success", "content": "മലയാളം call 123"},
        case_id=case_id, db_path=db_path,
    )
    extraction = registry.get_extractions(identifier, db_path=db_path)[0]
    return identifier, extraction


def test_case_evidence_extraction_chunk_and_persistence(tmp_path):
    db = tmp_path / "registry.sqlite"
    registry.initialize_database(db)
    case = registry.create_case("Case A", db_path=db)
    evidence_id, extraction = make_evidence(tmp_path, db, case_id=case["case_id"])
    chunk = registry.add_chunk(
        evidence_id=evidence_id, extraction_id=extraction["extraction_id"],
        chunk_text="call 123", chunk_number=0, char_offset_start=7,
        char_offset_end=15, db_path=db,
    )
    assert registry.list_evidence(case_id=case["case_id"], db_path=db)[0]["evidence_id"] == evidence_id
    assert registry.get_chunks(evidence_id, db_path=db)[0]["chunk_id"] == chunk["chunk_id"]
    assert registry.get_extractions(evidence_id, db_path=db)[0]["extraction_id"] == extraction["extraction_id"]

    with pytest.raises(ValueError, match="offsets"):
        registry.add_chunk(
            evidence_id=evidence_id, extraction_id=extraction["extraction_id"],
            chunk_text="wrong", chunk_number=1, char_offset_start=0,
            char_offset_end=5, db_path=db,
        )
    with pytest.raises(ValueError, match="does not belong"):
        registry.add_chunk(
            evidence_id="missing", extraction_id=extraction["extraction_id"],
            chunk_text="call 123", chunk_number=1, char_offset_start=7,
            char_offset_end=15, db_path=db,
        )

    with sqlite3.connect(db) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute("INSERT INTO cases VALUES (?,?,?,?,?,?)", (case["case_id"], "duplicate", "", "t", "t", "open"))
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute("INSERT INTO chunks VALUES (?,?,?,?,?,?,?,?,?,?,?)", ("missing-ref", "missing", extraction["extraction_id"], "x", 9, None, None, 0, 1, "test", "1"))

    registry.initialize_database(db)
    assert len(registry.get_extractions(evidence_id, db_path=db)) == 1
    assert registry.get_evidence(evidence_id, db_path=db) is not None


def test_migration_preserves_legacy_evidence_and_audit(tmp_path):
    db = tmp_path / "legacy.sqlite"
    source = tmp_path / "legacy.txt"
    source.write_text("legacy text", encoding="utf-8")
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    with sqlite3.connect(db) as connection:
        connection.execute("CREATE TABLE evidence (evidence_id TEXT PRIMARY KEY, file_name TEXT NOT NULL, file_path TEXT NOT NULL, file_size INTEGER, sha256 TEXT, file_type TEXT, metadata TEXT, extracted_content TEXT, extraction_status TEXT, integrity_status TEXT, created_at TEXT NOT NULL)")
        connection.execute("CREATE TABLE audit_logs (log_id INTEGER PRIMARY KEY AUTOINCREMENT, evidence_id TEXT, action TEXT NOT NULL, details TEXT, timestamp TEXT NOT NULL)")
        connection.execute("INSERT INTO evidence VALUES (?,?,?,?,?,?,?,?,?,?,?)", ("legacy-id", "legacy.txt", str(source), 11, digest, '{"actual_extension":".txt"}', "{}", "legacy text", "success", "baseline_recorded", "2026-01-01T00:00:00+00:00"))
        connection.execute("INSERT INTO audit_logs(evidence_id,action,details,timestamp) VALUES (?,?,?,?)", ("legacy-id", "old_event", "kept", "2026-01-01T00:00:00+00:00"))
    registry.initialize_database(db)
    assert registry.get_evidence("legacy-id", db_path=db)["sha256"] == digest
    assert registry.get_audit_logs("legacy-id", db_path=db)[0]["action"] == "old_event"
    migrated = registry.get_extractions("legacy-id", db_path=db)
    assert migrated[0]["extracted_text"] == "legacy text"
    registry.initialize_database(db)
    assert len(registry.get_extractions("legacy-id", db_path=db)) == 1


def test_shared_contract_rejects_bad_offsets(tmp_path):
    db = tmp_path / "contract.sqlite"
    registry.initialize_database(db)
    evidence_id, extraction = make_evidence(tmp_path, db)
    evidence = registry.get_evidence(evidence_id, db_path=db)
    extraction = registry.get_extractions(evidence_id, db_path=db)[0]
    with pytest.raises(Exception):
        EvidenceChunkContract.model_validate({
            "evidence": {
                "evidence_id": evidence_id, "case_id": None,
                "original_filename": evidence["file_name"], "source_reference": evidence["source_reference"],
                "stored_path": evidence["file_path"], "detected_file_type": ".txt",
                "declared_file_extension": ".txt", "file_size": evidence["file_size"],
                "sha256": evidence["sha256"], "ingestion_timestamp": evidence["created_at"], "processing_status": "processed",
            },
            "extraction": {**extraction, "extraction_metadata": {}},
            "chunk": {"chunk_id": "c", "evidence_id": evidence_id, "extraction_id": extraction["extraction_id"],
                      "chunk_text": "wrong", "chunk_number": 0, "char_offset_start": 0, "char_offset_end": 5,
                      "chunking_method": "test", "chunking_version": "1"},
        })


def test_case_and_provenance_api(tmp_path, monkeypatch):
    db = tmp_path / "api.sqlite"
    uploads = tmp_path / "incoming"
    monkeypatch.setattr(registry, "DATABASE_PATH", db)
    monkeypatch.setattr(main, "UPLOAD_DIR", uploads)
    monkeypatch.setattr(main, "SCAN_ROOTS", ())
    monkeypatch.setenv("FORENSIQ_BGE_M3_PATH", str(tmp_path / "no-api-test-model"))
    monkeypatch.setenv("FORENSIQ_INDEX_DIR", str(tmp_path / "no-api-test-index"))
    from backend.retrieval import semantic
    monkeypatch.setattr(semantic, "_MODELS", {})
    registry.initialize_database()
    uploads.mkdir()
    created = main.create_case_endpoint({"case_name": "API case"})
    case_id = created["case_id"]
    assert main.CaseRecord.model_validate(created).case_id == case_id
    upload = UploadFile(file=io.BytesIO(b"hello forensic world"), filename="note.txt")
    response = asyncio.run(main.upload_evidence(upload, case_id=case_id))
    evidence_id = response["evidence_id"]
    assert main.get_case_evidence_endpoint(case_id)[0]["evidence_id"] == evidence_id
    assert len(main.get_evidence_extractions_endpoint(evidence_id)) == 1
    assert main.get_evidence_chunks_endpoint(evidence_id)[0]["chunk_text"] == "hello forensic world"
    with pytest.raises(main.HTTPException) as missing:
        main.get_case_evidence_endpoint("missing")
    assert missing.value.status_code == 404


def test_upload_limits_read_only_duplicate_policy_and_scan_allowlist(tmp_path, monkeypatch):
    db = tmp_path / "controls.sqlite"
    uploads = tmp_path / "incoming"
    uploads.mkdir()
    monkeypatch.setattr(registry, "DATABASE_PATH", db)
    monkeypatch.setattr(main, "UPLOAD_DIR", uploads)
    monkeypatch.setattr(main, "MAX_UPLOAD_BYTES", 4)
    monkeypatch.setattr(main, "MAX_FOLDER_BYTES", 8)
    monkeypatch.setattr(main, "MAX_FOLDER_FILES", 2)
    monkeypatch.setenv("FORENSIQ_BGE_M3_PATH", str(tmp_path / "no-api-test-model"))
    monkeypatch.setenv("FORENSIQ_INDEX_DIR", str(tmp_path / "no-api-test-index"))
    from backend.retrieval import semantic
    monkeypatch.setattr(semantic, "_MODELS", {})
    registry.initialize_database()

    with pytest.raises(main.HTTPException) as too_large:
        asyncio.run(main.upload_evidence(UploadFile(file=io.BytesIO(b"12345"), filename="large.txt")))
    assert too_large.value.status_code == 413
    assert not list(uploads.iterdir())

    monkeypatch.setattr(main, "MAX_UPLOAD_BYTES", 64)
    response = asyncio.run(main.upload_evidence(UploadFile(file=io.BytesIO(b"safe"), filename="safe.txt"), case_id=None))
    stored = next(uploads.iterdir())
    assert stored.stat().st_mode & 0o222 == 0
    duplicate = asyncio.run(main.upload_evidence(UploadFile(file=io.BytesIO(b"safe"), filename="copy.txt"), case_id=None))
    assert duplicate["duplicate_detected"] is True
    assert duplicate["existing_records"][0]["evidence_id"] == response["evidence_id"]
    assert len(registry.list_evidence()) == 1
    assert len(list(uploads.iterdir())) == 2  # Documented: exact duplicate is retained, unregistered.

    authorized = tmp_path / "authorized"
    authorized.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    monkeypatch.setattr(main, "SCAN_ROOTS", (authorized.resolve(),))
    with pytest.raises(main.HTTPException) as denied:
        main.scan_folder_endpoint(str(outside))
    assert denied.value.status_code == 403

    traversal = asyncio.run(main.upload_folder(
        files=[UploadFile(file=io.BytesIO(b"x"), filename="x.txt")],
        relative_paths=["../escape.txt"],
        case_id=None,
    ))
    assert traversal["files_failed"] == 1
    assert not (tmp_path / "escape.txt").exists()


def test_real_http_case_evidence_extractions_chunks_and_provenance(live_api):
    client, db, _uploads = live_api
    created = client.json("POST", "/api/cases", {"case_name": "HTTP case", "case_description": "integration"}, expected=201)
    case_id = created["case_id"]
    uploaded = client.upload("http-evidence.txt", "Evidence phrase 42".encode(), case_id)
    evidence_id = uploaded["evidence_id"]

    evidence_rows = client.json("GET", "/api/evidence")
    assert any(row["evidence_id"] == evidence_id for row in evidence_rows)
    case_rows = client.json("GET", f"/api/cases/{case_id}/evidence")
    assert case_rows[0]["evidence_id"] == evidence_id
    assert case_rows[0]["case_id"] == case_id

    extractions = client.json("GET", f"/api/evidence/{evidence_id}/extractions")
    extraction = extractions[0]
    assert extraction["extracted_text"] == "Evidence phrase 42"
    chunks = client.json("GET", f"/api/evidence/{evidence_id}/chunks")
    assert chunks and chunks[0]["chunk_text"] == extraction["extracted_text"]
    provenance = client.json("GET", f"/api/evidence/{evidence_id}/provenance")
    envelope = EvidenceChunkContract.model_validate(provenance["chunks"][0])
    assert envelope.evidence.sha256 == uploaded["sha256"]
    assert envelope.chunk.chunk_text == "Evidence phrase 42"


def test_real_http_legacy_unassigned_and_integrity_verification(live_api, tmp_path):
    client, db, uploads = live_api
    source = tmp_path / "legacy-http.txt"
    source.write_text("legacy without case", encoding="utf-8")
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    evidence_id = registry.register_evidence(
        str(source), digest, {"extension": ".txt", "actual_extension": ".txt"}, {},
        {"extraction_status": "success", "content": "legacy without case"}, db_path=db,
    )
    legacy_list_row = next(row for row in client.json("GET", "/api/evidence") if row["evidence_id"] == evidence_id)
    assert legacy_list_row["case_id"] is None
    contract_record = client.json("GET", f"/api/evidence/{evidence_id}/provenance")
    assert contract_record["evidence"]["case_id"] is None
    assert contract_record["chunks"] == []

    uploaded = client.upload("protected.txt", b"original bytes")
    stored = uploads / next(path.name for path in uploads.iterdir() if path.name.endswith("_protected.txt"))
    assert stored.stat().st_mode & 0o222 == 0
    with pytest.raises(PermissionError):
        stored.open("wb")
    unchanged = client.json("POST", f"/api/evidence/{uploaded['evidence_id']}/verify")
    assert unchanged["integrity_status"] == "unchanged"

    stored.chmod(stored.stat().st_mode | 0o200)  # Simulate modification by an external privileged actor.
    stored.write_bytes(b"modified bytes")
    modified = client.json("POST", f"/api/evidence/{uploaded['evidence_id']}/verify")
    assert modified["integrity_status"] == "modified"
    assert modified["stored_sha256"] != modified["current_sha256"]


def test_real_http_lexical_search_and_provenance(live_api, monkeypatch, tmp_path):
    client, _db, _uploads = live_api
    monkeypatch.setenv("FORENSIQ_BGE_M3_PATH", str(tmp_path / "deliberately-missing-model"))
    monkeypatch.setenv("FORENSIQ_INDEX_DIR", str(tmp_path / "deliberately-missing-index"))
    client.upload("search-note.txt", "Malappuram message contact 5550199".encode())
    rebuilt = client.json("POST", "/api/search/rebuild", {})
    assert rebuilt["status"] == "ready" and rebuilt["indexed_chunks"] == 1
    result = client.json("POST", "/api/search", {"query": "Malappuram", "limit": 5})
    assert result["results"][0]["file_name"] == "search-note.txt"
    assert result["results"][0]["file_sha256"]
    assert result["results"][0]["chunk_id"]
    client.json("POST", "/api/search", {"query": "  "}, expected=422)
    unavailable = client.json("POST", "/api/search/rebuild-vectors", {}, expected=503)
    assert any(message in unavailable["detail"] for message in (
        "FAISS is required", "Local model directory is missing", "Local model weights are missing or incomplete",
    ))


def test_real_http_search_is_case_isolated_and_legacy_is_explicit(live_api):
    client, _db, _uploads = live_api
    case_a = client.json("POST", "/api/cases", {"case_name": "Isolation A"}, expected=201)["case_id"]
    case_b = client.json("POST", "/api/cases", {"case_name": "Isolation B"}, expected=201)["case_id"]
    client.upload("same-name.txt", b"shared phrase alpha marker", case_a)
    client.upload("same-name.txt", b"shared phrase beta marker", case_b)
    client.upload("same-name.txt", b"shared phrase legacy marker")

    only_a = client.json("POST", "/api/search", {"query": "shared phrase", "case_id": case_a})
    only_b = client.json("POST", "/api/search", {"query": "shared phrase", "case_id": case_b})
    legacy = client.json("POST", "/api/search", {"query": "shared phrase"})
    all_cases = client.json("POST", "/api/search", {"query": "shared phrase", "all_cases": True})

    assert only_a["results"] and {row["case_id"] for row in only_a["results"]} == {case_a}
    assert only_b["results"] and {row["case_id"] for row in only_b["results"]} == {case_b}
    assert legacy["results"] and {row["case_id"] for row in legacy["results"]} == {None}
    assert {row["case_id"] for row in all_cases["results"]} == {case_a, case_b, None}
    assert only_a["scope"]["kind"] == "case"
    assert legacy["scope"]["kind"] == "legacy_unassigned"
    assert all_cases["scope"]["kind"] == "all_cases"

