"""Optional, strictly local dense retrieval using the agreed model families."""

from __future__ import annotations

import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.evidence.evidence_registry import get_connection

_MODEL_LOCK = threading.Lock()
_MODELS: dict[str, Any] = {}
_MODEL_SPECS = {
    "bge-m3": ("FORENSIQ_BGE_M3_PATH", Path("models/bge-m3"), "BAAI/bge-m3"),
    "multilingual-e5-large": ("FORENSIQ_E5_LARGE_PATH", Path("models/multilingual-e5-large"), "intfloat/multilingual-e5-large"),
}


class RetrievalUnavailable(RuntimeError):
    """A required local model or inference dependency is unavailable."""


def _model_directory(model_name: str) -> Path:
    if model_name not in _MODEL_SPECS:
        raise ValueError("unsupported embedding model")
    env_name, default, _ = _MODEL_SPECS[model_name]
    path = Path(os.getenv(env_name, str(default))).expanduser().resolve()
    if not path.is_dir():
        raise RetrievalUnavailable(f"Local model directory is missing: {path}")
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
    model_version = os.getenv("FORENSIQ_" + model_name.upper().replace("-", "_") + "_REVISION", "local-unversioned")
    root = Path(os.getenv("FORENSIQ_INDEX_DIR", "data/index")).expanduser().resolve() / model_name / model_version
    return root / "vectors.faiss", root / "index.json"


def rebuild_vector_index(model_name: str = "bge-m3") -> dict[str, Any]:
    """Rebuild an exact IndexFlatIP and its stable SQLite position mapping."""
    try:
        import faiss
    except ImportError as error:
        raise RetrievalUnavailable("FAISS is required for dense retrieval; install faiss-cpu or faiss-gpu.") from error
    with get_connection() as connection:
        rows = connection.execute("""SELECT c.chunk_id,c.chunk_text FROM chunks c
            JOIN evidence e ON e.evidence_id=c.evidence_id ORDER BY c.chunk_id""").fetchall()
    if not rows:
        return {"model": model_name, "indexed_chunks": 0, "status": "empty"}
    vectors = encode_documents([row["chunk_text"] for row in rows], model_name)
    index = faiss.IndexFlatIP(int(vectors.shape[1]))
    index.add(vectors)
    index_path, metadata_path = _paths(model_name)
    index_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = index_path.with_suffix(".faiss.tmp")
    faiss.write_index(index, str(temporary))
    temporary.replace(index_path)
    revision = os.getenv("FORENSIQ_" + model_name.upper().replace("-", "_") + "_REVISION", "local-unversioned")
    index_version = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    metadata = {"model": _MODEL_SPECS[model_name][2], "revision": revision, "dimensions": int(vectors.shape[1]), "index_version": index_version, "chunk_ids": [row["chunk_id"] for row in rows]}
    metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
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
    return {**{key: value for key, value in metadata.items() if key != "chunk_ids"}, "indexed_chunks": len(rows), "index_path": str(index_path)}


def search_dense(query: str, model_name: str = "bge-m3", limit: int = 10) -> list[dict[str, Any]]:
    if not 1 <= limit <= 50:
        raise ValueError("limit must be between 1 and 50")
    try:
        import faiss
    except ImportError as error:
        raise RetrievalUnavailable("FAISS is required for dense retrieval; install faiss-cpu or faiss-gpu.") from error
    index_path, metadata_path = _paths(model_name)
    if not index_path.is_file() or not metadata_path.is_file():
        raise RetrievalUnavailable("Dense index is missing; rebuild the local vector index first.")
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    index = faiss.read_index(str(index_path))
    if index.ntotal != len(metadata.get("chunk_ids", [])):
        raise RetrievalUnavailable("Vector index metadata is inconsistent; rebuild the index.")
    vectors = encode_query(query, model_name)
    if index.d != vectors.shape[1]:
        raise RetrievalUnavailable("Dense index dimension does not match the query model.")
    scores, positions = index.search(vectors, min(limit, index.ntotal))
    found = []
    with get_connection() as connection:
        mapping_rows = connection.execute("""SELECT vector_position,chunk_id FROM vector_mappings
            WHERE model_name=? AND model_revision=? AND index_version=? ORDER BY vector_position""",
            (model_name, metadata["revision"], metadata["index_version"])).fetchall()
        if len(mapping_rows) != index.ntotal:
            raise RetrievalUnavailable("Vector-to-chunk mapping is missing or stale; rebuild the index.")
        position_map = {int(row["vector_position"]): row["chunk_id"] for row in mapping_rows}
        for rank, (position, score) in enumerate(zip(positions[0], scores[0]), 1):
            if position < 0:
                continue
            chunk_id = position_map.get(int(position))
            if chunk_id != metadata["chunk_ids"][int(position)]:
                raise RetrievalUnavailable("Vector-to-chunk mapping does not match the stored index; rebuild it.")
            row = connection.execute("""SELECT c.chunk_id,c.evidence_id,e.file_name,e.sha256 AS file_sha256,
                e.source_reference,c.chunk_text,c.page_number,c.message_number,c.char_offset_start,
                c.char_offset_end,c.extraction_id FROM chunks c JOIN evidence e ON e.evidence_id=c.evidence_id
                WHERE c.chunk_id=?""", (chunk_id,)).fetchone()
            if row is None:
                continue
            found.append({**dict(row), "branch": "dense", "rank": rank, "score": float(score), "embedding_model": metadata["model"], "embedding_model_version": metadata["revision"], "index_version": metadata["index_version"]})
    return found
