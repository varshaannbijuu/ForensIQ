"""Optional, strictly local dense retrieval using the agreed model families."""

from __future__ import annotations

import json
import hashlib
import logging
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.evidence.evidence_registry import get_connection

logger = logging.getLogger("forensiq.semantic")
_MODEL_LOCK = threading.Lock()
_REBUILD_LOCK = threading.Lock()
_MODELS: dict[str, Any] = {}
_MODEL_SPECS = {
    "bge-m3": ("FORENSIQ_BGE_M3_PATH", Path("models/bge-m3"), "BAAI/bge-m3"),
    "multilingual-e5-large": ("FORENSIQ_E5_LARGE_PATH", Path("models/multilingual-e5-large"), "intfloat/multilingual-e5-large"),
}
_MAPPING_VERSION = "chunk_id-position-v1"
_NORMALIZATION = "l2-float32-v1"


class RetrievalUnavailable(RuntimeError):
    """A required local model or inference dependency is unavailable."""


def _model_directory(model_name: str) -> Path:
    if model_name not in _MODEL_SPECS:
        raise ValueError("unsupported embedding model")
    env_name, default, _ = _MODEL_SPECS[model_name]
    path = Path(os.getenv(env_name, str(default))).expanduser().resolve()
    if not path.is_dir():
        raise RetrievalUnavailable(f"Local model directory is missing: {path}")
    if not any((path / filename).is_file() for filename in ("model.safetensors", "pytorch_model.bin", "model.safetensors.index.json", "pytorch_model.bin.index.json")):
        raise RetrievalUnavailable(f"Local model weights are missing or incomplete: {path}")
    return path


def load_embedder(model_name: str = "bge-m3"):
    """Load a local model only; never download a model during normal use."""
    if model_name in _MODELS:
        return _MODELS[model_name]
    path = _model_directory(model_name)
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    with _MODEL_LOCK:
        if model_name in _MODELS:
            return _MODELS[model_name]
        try:
            if model_name == "bge-m3":
                from FlagEmbedding import BGEM3FlagModel

                device = os.getenv("FORENSIQ_EMBEDDING_DEVICE", "cpu")
                model = BGEM3FlagModel(str(path), use_fp16=False, devices=device)
            else:
                from sentence_transformers import SentenceTransformer

                model = SentenceTransformer(str(path), device=os.getenv("FORENSIQ_EMBEDDING_DEVICE", "cpu"), local_files_only=True)
        except ImportError as error:
            package = "FlagEmbedding" if model_name == "bge-m3" else "sentence-transformers"
            raise RetrievalUnavailable(f"Install the optional local retrieval dependencies; missing {package}.") from error
        except Exception as error:
            raise RetrievalUnavailable(f"Could not load local {model_name} model from {path}.") from error
        _MODELS[model_name] = model
        return model


def encode_documents(texts: list[str], model_name: str = "bge-m3"):
    if not texts:
        return []
    model = load_embedder(model_name)
    if model_name == "bge-m3":
        result = model.encode(texts, batch_size=8, max_length=8192, return_dense=True, return_sparse=False, return_colbert_vecs=False)
        vectors = result["dense_vecs"]
    else:
        vectors = model.encode([f"passage: {text}" for text in texts], normalize_embeddings=False, convert_to_numpy=True, show_progress_bar=False)
    return _normalize_vectors(vectors)


def encode_query(query: str, model_name: str = "bge-m3"):
    model = load_embedder(model_name)
    if model_name == "bge-m3":
        result = model.encode([query], batch_size=1, max_length=8192, return_dense=True, return_sparse=False, return_colbert_vecs=False)
        vectors = result["dense_vecs"]
    else:
        vectors = model.encode([f"query: {query}"], normalize_embeddings=False, convert_to_numpy=True, show_progress_bar=False)
    return _normalize_vectors(vectors)


def _normalize_vectors(vectors):
    try:
        import numpy as np
    except ImportError as error:
        raise RetrievalUnavailable("NumPy is required for local vector retrieval.") from error
    values = np.asarray(vectors, dtype=np.float32)
    if values.ndim == 1:
        values = values.reshape(1, -1)
    norms = np.linalg.norm(values, axis=1, keepdims=True)
    if np.any(norms == 0):
        raise RetrievalUnavailable("Embedding model returned a zero vector.")
    return values / norms


def _paths(model_name: str) -> tuple[Path, Path]:
    model_version = _model_revision(model_name)
    root = Path(os.getenv("FORENSIQ_INDEX_DIR", "data/index")).expanduser().resolve() / model_name / model_version
    return root / "vectors.faiss", root / "index.json"


def _model_revision(model_name: str) -> str:
    env_name = "FORENSIQ_" + model_name.upper().replace("-", "_") + "_REVISION"
    configured = os.getenv(env_name)
    if configured:
        return configured
    model_dir = Path(os.getenv(_MODEL_SPECS[model_name][0], str(_MODEL_SPECS[model_name][1]))).expanduser()
    tree_dir = model_dir / ".cache" / "huggingface" / "trees"
    revisions = sorted(path.stem for path in tree_dir.glob("*.json")) if tree_dir.is_dir() else []
    return revisions[0] if len(revisions) == 1 else "local-unversioned"


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _chunk_fingerprint(rows) -> str:
    digest = hashlib.sha256()
    for row in rows:
        digest.update(str(row["chunk_id"]).encode("utf-8"))
        digest.update(b"\0")
        digest.update(hashlib.sha256(row["chunk_text"].encode("utf-8")).digest())
        digest.update(b"\n")
    return digest.hexdigest()


def _ensure_index_state(connection) -> None:
    connection.execute("""CREATE TABLE IF NOT EXISTS retrieval_index_state (
        model_name TEXT PRIMARY KEY, status TEXT NOT NULL, details TEXT NOT NULL DEFAULT '',
        updated_at TEXT NOT NULL)""")


def set_index_status(model_name: str, status: str, details: str = "") -> None:
    with get_connection() as connection:
        _ensure_index_state(connection)
        connection.execute("INSERT OR REPLACE INTO retrieval_index_state VALUES (?,?,?,?)", (
            model_name, status, details, datetime.now(timezone.utc).isoformat(),
        ))


def indexed_models() -> list[str]:
    models = set()
    with get_connection() as connection:
        if connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='vector_mappings'").fetchone():
            models.update(row[0] for row in connection.execute("SELECT DISTINCT model_name FROM vector_mappings"))
    for model_name in _MODEL_SPECS:
        index_path, metadata_path = _paths(model_name)
        if index_path.exists() or metadata_path.exists():
            models.add(model_name)
    return sorted(models)


def _reusable_vectors(model_name: str, rows) -> dict[str, Any]:
    """Return stored vectors by chunk ID, or {} unless they are provably current.

    The stored fingerprint covers every indexed chunk ID and its text, so a
    match proves none of those chunks changed since they were embedded. Any
    doubt (missing, corrupt, edited, deleted, other model) means a full encode.
    """
    index_path, metadata_path = _paths(model_name)
    if not index_path.is_file() or not metadata_path.is_file():
        return {}
    try:
        import faiss

        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        stored_ids = metadata["chunk_ids"]
        current = {row["chunk_id"]: row for row in rows}
        if (
            metadata["model"] != _MODEL_SPECS[model_name][2]
            or metadata["revision"] != _model_revision(model_name)
            or metadata["index_type"] != "IndexFlatIP"
            or metadata["normalization"] != _NORMALIZATION
            or metadata["mapping_version"] != _MAPPING_VERSION
            or any(chunk_id not in current for chunk_id in stored_ids)
            or _chunk_fingerprint([current[chunk_id] for chunk_id in stored_ids]) != metadata["chunk_fingerprint"]
            or _file_sha256(index_path) != metadata["index_sha256"]
        ):
            return {}
        index = faiss.read_index(str(index_path))
        if index.ntotal != len(stored_ids) or len(set(stored_ids)) != len(stored_ids):
            return {}
        return dict(zip(stored_ids, index.reconstruct_n(0, index.ntotal)))
    except Exception:
        logger.warning("Stored vectors for %s cannot be reused; re-encoding all chunks.", model_name, exc_info=True)
        return {}


def _encode_rows(rows, model_name: str, reuse_vectors: bool):
    reusable = _reusable_vectors(model_name, rows) if reuse_vectors else {}
    pending = [row for row in rows if row["chunk_id"] not in reusable]
    encoded = encode_documents([row["chunk_text"] for row in pending], model_name)
    if not reusable:
        return encoded, len(pending)
    import numpy as np

    new_vectors = {row["chunk_id"]: vector for row, vector in zip(pending, encoded)}
    return np.stack([
        reusable[row["chunk_id"]] if row["chunk_id"] in reusable else new_vectors[row["chunk_id"]]
        for row in rows
    ]).astype(np.float32), len(pending)


def rebuild_vector_index(model_name: str = "bge-m3", *, reuse_vectors: bool = False) -> dict[str, Any]:
    """Rebuild an exact IndexFlatIP and its stable SQLite position mapping.

    With ``reuse_vectors`` only chunks absent from a verified existing index are
    embedded; otherwise every chunk is encoded again.
    """
    with _REBUILD_LOCK:
        return _rebuild_vector_index(model_name, reuse_vectors)


def _rebuild_vector_index(model_name: str, reuse_vectors: bool) -> dict[str, Any]:
    with get_connection() as connection:
        _ensure_index_state(connection)
        connection.execute("INSERT OR REPLACE INTO retrieval_index_state VALUES (?,?,?,?)", (model_name, "rebuilding", "Vector index rebuild is in progress.", datetime.now(timezone.utc).isoformat()))
        rows = connection.execute("""SELECT c.chunk_id,c.chunk_text FROM chunks c
            JOIN evidence e ON e.evidence_id=c.evidence_id ORDER BY c.chunk_id""").fetchall()
    if not rows:
        index_path, metadata_path = _paths(model_name)
        index_path.unlink(missing_ok=True)
        metadata_path.unlink(missing_ok=True)
        with get_connection() as connection:
            if connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='vector_mappings'").fetchone():
                connection.execute("DELETE FROM vector_mappings WHERE model_name=?", (model_name,))
            connection.execute("DELETE FROM retrieval_indexes WHERE embedding_model=?", (_MODEL_SPECS[model_name][2],))
            _ensure_index_state(connection)
            connection.execute("INSERT OR REPLACE INTO retrieval_index_state VALUES (?,?,?,?)", (model_name, "empty", "No chunks remain.", datetime.now(timezone.utc).isoformat()))
        return {"model": model_name, "indexed_chunks": 0, "status": "empty"}
    # Check local model availability before loading the native FAISS extension.
    # This keeps lexical-only deployments independent of FAISS and avoids
    # unnecessary native initialization during each API upload.
    vectors, encoded_chunks = _encode_rows(rows, model_name, reuse_vectors)
    try:
        import faiss
    except ImportError as error:
        raise RetrievalUnavailable("FAISS is required for dense retrieval; install faiss-cpu or faiss-gpu.") from error
    index = faiss.IndexFlatIP(int(vectors.shape[1]))
    index.add(vectors)
    index_path, metadata_path = _paths(model_name)
    index_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = index_path.with_suffix(".faiss.tmp")
    faiss.write_index(index, str(temporary))
    temporary.replace(index_path)
    revision = _model_revision(model_name)
    index_version = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    metadata = {
        "model": _MODEL_SPECS[model_name][2], "revision": revision,
        "dimensions": int(vectors.shape[1]), "index_version": index_version,
        "index_type": "IndexFlatIP", "vector_count": int(index.ntotal),
        "normalization": _NORMALIZATION, "mapping_version": _MAPPING_VERSION,
        "chunk_fingerprint": _chunk_fingerprint(rows),
        "index_sha256": _file_sha256(index_path),
        "chunk_ids": [row["chunk_id"] for row in rows],
    }
    metadata_temporary = metadata_path.with_suffix(".json.tmp")
    metadata_temporary.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    metadata_temporary.replace(metadata_path)
    with get_connection() as connection:
        connection.execute("""CREATE TABLE IF NOT EXISTS vector_mappings (
            model_name TEXT NOT NULL, model_revision TEXT NOT NULL, index_version TEXT NOT NULL,
            vector_position INTEGER NOT NULL, chunk_id TEXT NOT NULL,
            PRIMARY KEY(model_name,model_revision,index_version,vector_position),
            FOREIGN KEY(chunk_id) REFERENCES chunks(chunk_id) ON DELETE CASCADE
        )""")
        connection.execute("DELETE FROM vector_mappings WHERE model_name=?", (model_name,))
        connection.executemany("INSERT INTO vector_mappings VALUES (?,?,?,?,?)", [(model_name, revision, index_version, pos, row["chunk_id"]) for pos, row in enumerate(rows)])
        connection.executemany("INSERT OR REPLACE INTO retrieval_indexes VALUES (?,?,?,?,?,?)", [(row["chunk_id"], _MODEL_SPECS[model_name][2], revision, int(vectors.shape[1]), index_version, datetime.now(timezone.utc).isoformat()) for row in rows])
        _ensure_index_state(connection)
        connection.execute("INSERT OR REPLACE INTO retrieval_index_state VALUES (?,?,?,?)", (model_name, "ready", "", datetime.now(timezone.utc).isoformat()))
    return {**{key: value for key, value in metadata.items() if key != "chunk_ids"}, "indexed_chunks": len(rows), "encoded_chunks": encoded_chunks, "index_path": str(index_path)}


def search_dense(query: str, model_name: str = "bge-m3", limit: int = 10, *, case_id: str | None = None, all_cases: bool = False) -> list[dict[str, Any]]:
    if not 1 <= limit <= 50:
        raise ValueError("limit must be between 1 and 50")
    index_path, metadata_path = _paths(model_name)
    with get_connection() as connection:
        if connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='retrieval_index_state'").fetchone():
            state = connection.execute("SELECT status,details FROM retrieval_index_state WHERE model_name=?", (model_name,)).fetchone()
            if state and state["status"] in {"rebuilding", "needs_repair"}:
                raise RetrievalUnavailable(state["details"] or "Dense index needs repair; rebuild it before searching.")
    if not index_path.is_file() or not metadata_path.is_file():
        raise RetrievalUnavailable("Dense index is missing; rebuild the local vector index first.")
    try:
        import faiss
    except ImportError as error:
        raise RetrievalUnavailable("FAISS is required for dense retrieval; install faiss-cpu or faiss-gpu.") from error
    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        if metadata.get("index_type") != "IndexFlatIP" or metadata.get("normalization") != _NORMALIZATION:
            raise RetrievalUnavailable("Vector index configuration is incompatible; rebuild the index.")
        if metadata.get("index_sha256") != _file_sha256(index_path):
            raise RetrievalUnavailable("Dense index file hash mismatch; the index may be corrupt. Rebuild it.")
        index = faiss.read_index(str(index_path))
    except RetrievalUnavailable:
        raise
    except Exception as error:
        raise RetrievalUnavailable("Dense index metadata or FAISS file is invalid; rebuild it.") from error
    if index.ntotal != metadata.get("vector_count") or index.ntotal != len(metadata.get("chunk_ids", [])):
        raise RetrievalUnavailable("Vector index metadata is inconsistent; rebuild the index.")
    if getattr(index, "metric_type", None) != faiss.METRIC_INNER_PRODUCT:
        raise RetrievalUnavailable("Loaded FAISS index is not an inner-product index; rebuild it.")
    if len(set(metadata["chunk_ids"])) != index.ntotal:
        raise RetrievalUnavailable("Vector index metadata contains duplicate chunk IDs; rebuild the index.")
    with get_connection() as connection:
        current_rows = connection.execute("""SELECT c.chunk_id,c.chunk_text FROM chunks c
            JOIN evidence e ON e.evidence_id=c.evidence_id ORDER BY c.chunk_id""").fetchall()
    if _chunk_fingerprint(current_rows) != metadata.get("chunk_fingerprint"):
        raise RetrievalUnavailable("Dense index is stale because source chunks changed; rebuild it.")
    vectors = encode_query(query, model_name)
    if index.d != vectors.shape[1]:
        raise RetrievalUnavailable("Dense index dimension does not match the query model.")
    # IndexFlatIP is exact; retrieve all positions so filtering cannot discard
    # an in-scope result merely because out-of-scope vectors ranked higher.
    scores, positions = index.search(vectors, index.ntotal)
    found = []
    with get_connection() as connection:
        mapping_rows = connection.execute("""SELECT vector_position,chunk_id FROM vector_mappings
            WHERE model_name=? AND model_revision=? AND index_version=? ORDER BY vector_position""",
            (model_name, metadata["revision"], metadata["index_version"])).fetchall()
        if len(mapping_rows) != index.ntotal:
            raise RetrievalUnavailable("Vector-to-chunk mapping is missing or stale; rebuild the index.")
        position_map = {int(row["vector_position"]): row["chunk_id"] for row in mapping_rows}
        if metadata.get("mapping_version") != _MAPPING_VERSION or len(position_map) != index.ntotal:
            raise RetrievalUnavailable("Vector-to-chunk mapping version is invalid; rebuild the index.")
        scoped_rank = 0
        for position, score in zip(positions[0], scores[0]):
            if position < 0:
                continue
            chunk_id = position_map.get(int(position))
            if chunk_id != metadata["chunk_ids"][int(position)]:
                raise RetrievalUnavailable("Vector-to-chunk mapping does not match the stored index; rebuild it.")
            row = connection.execute("""SELECT c.chunk_id,c.evidence_id,e.case_id,e.file_name,e.sha256 AS file_sha256,
                e.source_reference,c.chunk_text,c.page_number,c.message_number,c.char_offset_start,
                c.char_offset_end,c.extraction_id FROM chunks c JOIN evidence e ON e.evidence_id=c.evidence_id
                WHERE c.chunk_id=?""", (chunk_id,)).fetchone()
            if row is None:
                continue
            if not all_cases and row["case_id"] != case_id:
                continue
            scoped_rank += 1
            found.append({**dict(row), "branch": "dense", "rank": scoped_rank, "score": float(score), "embedding_model": metadata["model"], "embedding_model_version": metadata["revision"], "index_version": metadata["index_version"]})
            if len(found) >= limit:
                break
    return found
