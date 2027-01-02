"""Folder uploads index once per batch without changing evidence guarantees."""

import asyncio
import hashlib
import io
import threading
import time

import numpy as np
import pytest
from starlette.datastructures import UploadFile

from backend.api import main
from backend.evidence import evidence_registry as registry
from backend.retrieval import semantic
from tests.test_data_contract import live_api  # noqa: F401


def _vector(text):
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    values = np.frombuffer(digest, dtype=np.uint8).astype(np.float32) + 1
    return values / np.linalg.norm(values)


@pytest.fixture
def env(tmp_path, monkeypatch):
    pytest.importorskip("faiss")
    monkeypatch.setattr(registry, "DATABASE_PATH", tmp_path / "batch.sqlite")
    monkeypatch.setattr(main, "UPLOAD_DIR", tmp_path / "incoming")
    monkeypatch.setenv("FORENSIQ_INDEX_DIR", str(tmp_path / "indexes"))
    monkeypatch.setenv("FORENSIQ_BGE_M3_REVISION", "batch-test")
    registry.initialize_database()
    calls = []

    def encode(texts, _model="bge-m3"):
        calls.append(list(texts))
        return np.asarray([_vector(text) for text in texts], dtype=np.float32) if texts else []

    monkeypatch.setattr(semantic, "encode_documents", encode)
    monkeypatch.setattr(semantic, "encode_query", lambda query, _model="bge-m3": _vector(query).reshape(1, -1))
    return calls


def _upload(items, case_id=None):
    return asyncio.run(main.upload_folder(
        files=[UploadFile(file=io.BytesIO(data), filename=path.split("/")[-1]) for path, data in items],
        relative_paths=[path for path, _ in items], case_id=case_id,
    ))


def test_batch_embeds_once_and_later_batches_embed_only_new_chunks(env, monkeypatch):
    lexical = []
    original = main.rebuild_lexical_indexes
    monkeypatch.setattr(main, "rebuild_lexical_indexes", lambda: lexical.append(1) or original())
    case_a = registry.create_case("A")["case_id"]
    case_b = registry.create_case("B")["case_id"]
    first = [(f"evidence/file{number}.txt", f"first batch document {number}".encode()) for number in range(15)]

    result = _upload(first, case_a)
    assert result["files_processed"] == 15
    assert result["retrieval_indexing"] == {"lexical": "15", "dense": "15"}
    assert [len(call) for call in env] == [15] and len(lexical) == 1

    for item, (path, data) in zip(result["processed_files"], first):
        row = registry.get_evidence(item["evidence_id"])
        assert row["sha256"] == hashlib.sha256(data).hexdigest()
        assert (row["case_id"], row["relative_path"], row["folder_id"]) == (case_a, path, result["folder_id"])
        assert item["retrieval_indexing"]["dense"] == "15"

    _upload([("more/new.txt", b"second batch document"), ("more/copy.txt", first[0][1])], case_b)
    assert env[1:] == [["second batch document"]]

    # Every vector, reused or new, still belongs to its own chunk and case.
    for text, case_id in (("first batch document 7", case_a), ("second batch document", case_b)):
        top = semantic.search_dense(text, limit=1, case_id=case_id)[0]
        assert top["chunk_text"] == text and top["score"] == pytest.approx(1.0, abs=1e-5)
    assert {row["case_id"] for row in semantic.search_dense("first batch document 7", limit=50, case_id=case_b)} == {case_b}


@pytest.mark.parametrize("damage", ["edited_chunk", "corrupt_index"])
def test_untrusted_vectors_are_never_reused(env, tmp_path, damage):
    _upload([("a/one.txt", b"alpha text"), ("a/two.txt", b"beta text")])
    if damage == "edited_chunk":
        with registry.get_connection() as connection:
            connection.execute("UPDATE chunks SET chunk_text='alpha edit' WHERE chunk_text='alpha text'")
    else:
        next((tmp_path / "indexes").rglob("vectors.faiss")).write_bytes(b"corrupt")
    _upload([("b/three.txt", b"gamma text")])
    assert len(env[-1]) == 3


def test_explicit_rebuild_still_encodes_everything(env):
    _upload([("a/one.txt", b"alpha text")])
    semantic.rebuild_vector_index("bge-m3")
    assert [len(call) for call in env] == [1, 1]


def test_files_registered_before_size_limit_are_still_indexed(env, monkeypatch):
    monkeypatch.setattr(main, "MAX_FOLDER_BYTES", 12)
    # Hide declared sizes so the limit is discovered while streaming.
    files = [UploadFile(file=io.BytesIO(data), filename=name) for name, data in (("1.txt", b"kept text"), ("2.txt", b"too large"))]
    for item in files:
        item.size = None
    with pytest.raises(main.HTTPException) as error:
        asyncio.run(main.upload_folder(files=files, relative_paths=["f/1.txt", "f/2.txt"], case_id=None))
    assert error.value.status_code == 413
    assert env == [["kept text"]]


def test_failed_item_has_reason_and_does_not_stop_batch(env, monkeypatch):
    original = main.extract_metadata
    monkeypatch.setattr(main, "extract_metadata", lambda path: (_ for _ in ()).throw(RuntimeError("C:/secret")) if path.endswith("bad.txt") else original(path))
    result = _upload([("f/bad.txt", b"bad"), ("../x.txt", b"x"), ("f/good.txt", b"good text")])
    assert result["files_processed"] == 1 and result["files_failed"] == 2
    assert "RuntimeError" in result["failed_files"][0]["error"] and "secret" not in str(result["failed_files"])
    assert result["failed_files"][1]["error"] == "Invalid relative file path."


def test_progress_is_served_while_upload_is_running(live_api, monkeypatch):  # noqa: F811
    client, _db, _uploads = live_api
    release = threading.Event()
    monkeypatch.setattr(main, "index_ingested_evidence", lambda _context: release.wait(10) and {"lexical": "1", "dense": "1"})
    boundary = "progress-boundary"
    fields = "".join(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n' for name, value in (("relative_paths", "f/a.txt"), ("upload_id", "up-1")))
    body = (fields + f'--{boundary}\r\nContent-Disposition: form-data; name="files"; filename="a.txt"\r\n\r\nhello\r\n--{boundary}--\r\n').encode()
    done = []
    worker = threading.Thread(target=lambda: done.append(client.request("POST", "/api/upload-folder", body=body, headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})))
    client.json("GET", "/api/upload-progress/up-1", expected=404)
    worker.start()
    try:
        deadline = time.monotonic() + 4
        while time.monotonic() < deadline and main._UPLOAD_PROGRESS.get("up-1", {}).get("phase") != "indexing":
            time.sleep(0.02)
        progress = client.json("GET", "/api/upload-progress/up-1")
        assert progress["phase"] == "indexing" and progress["files_done"] == progress["files_total"] == 1
        assert not done
    finally:
        release.set()
        worker.join(10)
    assert done[0]["files_processed"] == 1
    assert client.json("GET", "/api/upload-progress/up-1")["phase"] == "completed"
