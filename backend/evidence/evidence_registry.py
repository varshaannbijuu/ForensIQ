"""SQLite persistence for authoritative cases, evidence and provenance."""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DATABASE_PATH = Path("data/forensiq.db")
SCHEMA_VERSION = 3


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_connection(db_path: str | Path | None = None) -> sqlite3.Connection:
    """Open a local connection with foreign-key enforcement enabled."""
    path = Path(db_path) if db_path is not None else DATABASE_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def _columns(connection: sqlite3.Connection, table: str) -> set[str]:
    return {row["name"] for row in connection.execute(f"PRAGMA table_info({table})")}


def initialize_database(db_path: str | Path | None = None) -> None:
    """Apply additive, transactional migrations without rebuilding legacy tables."""
    with get_connection(db_path) as connection:
        connection.execute("PRAGMA journal_mode = DELETE")
        connection.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)")
        connection.execute("""CREATE TABLE IF NOT EXISTS cases (
            case_id TEXT PRIMARY KEY,
            case_name TEXT NOT NULL CHECK(length(trim(case_name)) > 0),
            case_description TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            case_status TEXT NOT NULL DEFAULT 'open' CHECK(case_status IN ('open','closed','archived'))
        )""")
        connection.execute("""CREATE TABLE IF NOT EXISTS evidence_folders (
            folder_id TEXT PRIMARY KEY,
            folder_name TEXT NOT NULL,
            source_reference TEXT NOT NULL DEFAULT '',
            ingestion_type TEXT NOT NULL DEFAULT 'upload',
            created_at TEXT NOT NULL
        )""")
        connection.execute("""CREATE TABLE IF NOT EXISTS evidence (
            evidence_id TEXT PRIMARY KEY,
            file_name TEXT NOT NULL,
            file_path TEXT NOT NULL,
            file_size INTEGER,
            sha256 TEXT,
            file_type TEXT,
            metadata TEXT,
            extracted_content TEXT,
            extraction_status TEXT,
            integrity_status TEXT,
            created_at TEXT NOT NULL
        )""")
        connection.execute("""CREATE TABLE IF NOT EXISTS audit_logs (
            log_id INTEGER PRIMARY KEY AUTOINCREMENT,
            evidence_id TEXT,
            action TEXT NOT NULL,
            details TEXT,
            timestamp TEXT NOT NULL,
            FOREIGN KEY(evidence_id) REFERENCES evidence(evidence_id)
        )""")
        evidence_columns = _columns(connection, "evidence")
        additions = {
            "case_id": "TEXT REFERENCES cases(case_id)",
            "source_reference": "TEXT",
            "detected_file_type": "TEXT",
            "declared_file_extension": "TEXT",
            "acquisition_timestamp": "TEXT",
            "processing_status": "TEXT NOT NULL DEFAULT 'processed'",
            "folder_id": "TEXT REFERENCES evidence_folders(folder_id)",
            "relative_path": "TEXT",
        }
        for name, definition in additions.items():
            if name not in evidence_columns:
                connection.execute(f"ALTER TABLE evidence ADD COLUMN {name} {definition}")
        # Preserve the historical audit trail after evidence removal. Existing
        # logs retain their evidence_id as a historical reference, not a live FK.
        if any(row["table"] == "evidence" for row in connection.execute("PRAGMA foreign_key_list(audit_logs)")):
            connection.execute("""CREATE TABLE audit_logs_without_evidence_fk (
                log_id INTEGER PRIMARY KEY AUTOINCREMENT, evidence_id TEXT,
                action TEXT NOT NULL, details TEXT, timestamp TEXT NOT NULL)""")
            connection.execute("INSERT INTO audit_logs_without_evidence_fk SELECT log_id,evidence_id,action,details,timestamp FROM audit_logs")
            connection.execute("DROP TABLE audit_logs")
            connection.execute("ALTER TABLE audit_logs_without_evidence_fk RENAME TO audit_logs")
        # Recover folder grouping for previously uploaded folder trees whose
        # persisted path already contains the generated folder directory.
        for row in connection.execute("SELECT evidence_id,file_path,created_at FROM evidence WHERE folder_id IS NULL").fetchall():
            stored = Path(row["file_path"])
            folder_parent = next((part for part in stored.parents if part.name.startswith("folder_")), None)
            if folder_parent is None:
                continue
            folder_id = folder_parent.name.removeprefix("folder_")
            connection.execute("INSERT OR IGNORE INTO evidence_folders VALUES (?,?,?,?,?)", (
                folder_id, folder_parent.name, str(folder_parent), "upload", row["created_at"],
            ))
            try:
                relative_path = str(stored.relative_to(folder_parent))
            except ValueError:
                relative_path = stored.name
            connection.execute("UPDATE evidence SET folder_id=?,relative_path=? WHERE evidence_id=?", (folder_id, relative_path, row["evidence_id"]))
        connection.execute("CREATE INDEX IF NOT EXISTS idx_evidence_folder ON evidence(folder_id)")
        connection.execute("""CREATE TABLE IF NOT EXISTS extractions (
            extraction_id TEXT PRIMARY KEY,
            evidence_id TEXT NOT NULL,
            extracted_text TEXT NOT NULL,
            parser_name TEXT NOT NULL,
            parser_version TEXT NOT NULL,
            extraction_timestamp TEXT NOT NULL,
            extraction_status TEXT NOT NULL,
            extraction_metadata TEXT NOT NULL DEFAULT '{}',
            FOREIGN KEY(evidence_id) REFERENCES evidence(evidence_id) ON DELETE RESTRICT
        )""")
        connection.execute("""CREATE TABLE IF NOT EXISTS chunks (
            chunk_id TEXT PRIMARY KEY,
            evidence_id TEXT NOT NULL,
            extraction_id TEXT NOT NULL,
            chunk_text TEXT NOT NULL,
            chunk_number INTEGER NOT NULL CHECK(chunk_number >= 0),
            page_number INTEGER CHECK(page_number IS NULL OR page_number > 0),
            message_number INTEGER CHECK(message_number IS NULL OR message_number > 0),
            char_offset_start INTEGER NOT NULL CHECK(char_offset_start >= 0),
            char_offset_end INTEGER NOT NULL CHECK(char_offset_end >= char_offset_start),
            chunking_method TEXT NOT NULL,
            chunking_version TEXT NOT NULL,
            FOREIGN KEY(evidence_id) REFERENCES evidence(evidence_id) ON DELETE RESTRICT,
            FOREIGN KEY(extraction_id) REFERENCES extractions(extraction_id) ON DELETE RESTRICT
        )""")
        connection.execute("""CREATE TABLE IF NOT EXISTS retrieval_indexes (
            chunk_id TEXT NOT NULL,
            embedding_model TEXT NOT NULL,
            embedding_model_version TEXT NOT NULL,
            embedding_dimensions INTEGER NOT NULL CHECK(embedding_dimensions > 0),
            index_version TEXT NOT NULL,
            indexing_timestamp TEXT NOT NULL,
            PRIMARY KEY(chunk_id, embedding_model, embedding_model_version, index_version),
            FOREIGN KEY(chunk_id) REFERENCES chunks(chunk_id) ON DELETE RESTRICT
        )""")
        connection.execute("CREATE INDEX IF NOT EXISTS idx_evidence_case ON evidence(case_id)")
        connection.execute("CREATE INDEX IF NOT EXISTS idx_extractions_evidence ON extractions(evidence_id)")
        connection.execute("CREATE INDEX IF NOT EXISTS idx_chunks_evidence ON chunks(evidence_id)")
        connection.execute("CREATE INDEX IF NOT EXISTS idx_chunks_extraction ON chunks(extraction_id)")
        # Copy legacy derived text into its owned table once; the original columns
        # remain as a read-compatibility projection for the existing frontend.
        for row in connection.execute("""SELECT evidence_id, extracted_content, extraction_status, created_at
                FROM evidence WHERE extracted_content IS NOT NULL
                AND NOT EXISTS (SELECT 1 FROM extractions x WHERE x.evidence_id = evidence.evidence_id)"""):
            legacy_extraction_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"forensiq:legacy-extraction:{row['evidence_id']}"))
            connection.execute("INSERT OR IGNORE INTO extractions VALUES (?,?,?,?,?,?,?,?)", (
                legacy_extraction_id, row["evidence_id"], row["extracted_content"],
                "legacy.database", "1", row["created_at"], row["extraction_status"] or "unknown",
                json.dumps({"migrated_from_legacy": True}),
            ))
        connection.execute("INSERT OR IGNORE INTO schema_migrations(version, applied_at) VALUES (?, ?)", (SCHEMA_VERSION, _utc_now()))


def create_case(case_name: str, case_description: str = "", case_status: str = "open", *, case_id: str | None = None, db_path: str | Path | None = None) -> dict[str, Any]:
    if not isinstance(case_name, str) or not case_name.strip():
        raise ValueError("case_name must not be empty")
    if case_status not in {"open", "closed", "archived"}:
        raise ValueError("invalid case_status")
    now = _utc_now()
    identifier = case_id or str(uuid.uuid4())
    with get_connection(db_path) as connection:
        connection.execute("INSERT INTO cases VALUES (?, ?, ?, ?, ?, ?)", (identifier, case_name.strip(), case_description, now, now, case_status))
        row = connection.execute("SELECT * FROM cases WHERE case_id = ?", (identifier,)).fetchone()
    return dict(row)


def list_cases(*, db_path: str | Path | None = None) -> list[dict[str, Any]]:
    with get_connection(db_path) as connection:
        return [dict(row) for row in connection.execute("SELECT * FROM cases ORDER BY created_at DESC")]


def register_evidence(file_path: str, sha256: str, file_type: dict[str, Any], metadata: dict[str, Any], extraction: dict[str, Any], *, case_id: str | None = None, evidence_id: str | None = None, source_reference: str | None = None, original_filename: str | None = None, folder_id: str | None = None, folder_name: str | None = None, folder_source_reference: str | None = None, folder_ingestion_type: str = "upload", relative_path: str | None = None, db_path: str | Path | None = None) -> str:
    """Register an original and its first extraction while preserving legacy columns."""
    path = Path(file_path)
    if len(sha256) != 64 or any(c not in "0123456789abcdef" for c in sha256.lower()):
        raise ValueError("sha256 must be a 64-character hexadecimal digest")
    identifier = evidence_id or str(uuid.uuid4())
    extraction_id = str(uuid.uuid4())
    now = _utc_now()
    content = extraction.get("content") or ""
    parser_name = "forensiq.file_parser.extract_content"
    parser_version = "1"
    with get_connection(db_path) as connection:
        if folder_id:
            connection.execute("INSERT OR IGNORE INTO evidence_folders VALUES (?,?,?,?,?)", (
                folder_id, folder_name or folder_id, folder_source_reference or "",
                folder_ingestion_type, now,
            ))
        connection.execute("""INSERT INTO evidence (
            evidence_id,file_name,file_path,file_size,sha256,file_type,metadata,extracted_content,
            extraction_status,integrity_status,created_at,case_id,source_reference,detected_file_type,
            declared_file_extension,processing_status,folder_id,relative_path
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", (
            identifier, original_filename or path.name, str(path.resolve()), path.stat().st_size, sha256,
            json.dumps(file_type, ensure_ascii=False), json.dumps(metadata, ensure_ascii=False),
            content, extraction.get("extraction_status"), "baseline_recorded", now, case_id,
            source_reference or str(path.name), file_type.get("actual_extension"),
            file_type.get("extension"), "processed" if extraction.get("extraction_status") == "success" else "processing_failed",
            folder_id, relative_path,
        ))
        connection.execute("INSERT INTO extractions VALUES (?,?,?,?,?,?,?,?)", (
            extraction_id, identifier, content, parser_name, parser_version, now,
            extraction.get("extraction_status", "unknown"),
            json.dumps({key: value for key, value in extraction.items() if key not in {"content", "file_name"}}, ensure_ascii=False),
        ))
        connection.execute("INSERT INTO audit_logs(evidence_id,action,details,timestamp) VALUES(?,?,?,?)", (identifier, "evidence_registered", "Evidence metadata, hash and extraction result recorded", now))
    return identifier


def add_chunk(*, evidence_id: str, extraction_id: str, chunk_text: str, chunk_number: int, char_offset_start: int, char_offset_end: int, chunking_method: str = "character_window", chunking_version: str = "1", page_number: int | None = None, message_number: int | None = None, chunk_id: str | None = None, db_path: str | Path | None = None) -> dict[str, Any]:
    """Add a chunk whose offsets are Unicode code-point offsets into extracted_text."""
    if not isinstance(chunk_text, str) or not chunk_text:
        raise ValueError("chunk_text must not be empty")
    if char_offset_start < 0 or char_offset_end < char_offset_start:
        raise ValueError("invalid character offsets")
    identifier = chunk_id or str(uuid.uuid4())
    with get_connection(db_path) as connection:
        extraction = connection.execute("SELECT evidence_id, extracted_text FROM extractions WHERE extraction_id = ?", (extraction_id,)).fetchone()
        if extraction is None or extraction["evidence_id"] != evidence_id:
            raise ValueError("extraction does not belong to evidence")
        source_text = extraction["extracted_text"]
        if char_offset_end > len(source_text) or source_text[char_offset_start:char_offset_end] != chunk_text:
            raise ValueError("chunk offsets must select chunk_text from extracted_text")
        connection.execute("INSERT INTO chunks VALUES (?,?,?,?,?,?,?,?,?,?,?)", (
            identifier, evidence_id, extraction_id, chunk_text, chunk_number, page_number,
            message_number, char_offset_start, char_offset_end, chunking_method, chunking_version,
        ))
        row = connection.execute("SELECT * FROM chunks WHERE chunk_id = ?", (identifier,)).fetchone()
    return dict(row)


def get_connection_compat() -> sqlite3.Connection:
    """Compatibility helper retained for callers using the default database."""
    return get_connection()


def list_evidence(*, case_id: str | None = None, db_path: str | Path | None = None) -> list[dict[str, Any]]:
    with get_connection(db_path) as connection:
        if case_id is None:
            rows = connection.execute("SELECT * FROM evidence ORDER BY created_at DESC")
        else:
            rows = connection.execute("SELECT * FROM evidence WHERE case_id = ? ORDER BY created_at DESC", (case_id,))
        return [dict(row) for row in rows]


def get_evidence(evidence_id: str, *, db_path: str | Path | None = None) -> dict[str, Any] | None:
    with get_connection(db_path) as connection:
        row = connection.execute("SELECT * FROM evidence WHERE evidence_id = ?", (evidence_id,)).fetchone()
        return dict(row) if row else None


def get_extractions(evidence_id: str, *, db_path: str | Path | None = None) -> list[dict[str, Any]]:
    with get_connection(db_path) as connection:
        rows = connection.execute("SELECT * FROM extractions WHERE evidence_id = ? ORDER BY extraction_timestamp", (evidence_id,))
        return [dict(row) for row in rows]


def get_chunks(evidence_id: str, *, db_path: str | Path | None = None) -> list[dict[str, Any]]:
    with get_connection(db_path) as connection:
        rows = connection.execute("SELECT * FROM chunks WHERE evidence_id = ? ORDER BY chunk_number", (evidence_id,))
        return [dict(row) for row in rows]


def add_audit_log(evidence_id: str | None, action: str, details: str, *, db_path: str | Path | None = None) -> None:
    with get_connection(db_path) as connection:
        connection.execute("INSERT INTO audit_logs(evidence_id,action,details,timestamp) VALUES(?,?,?,?)", (evidence_id, action, details, _utc_now()))


def get_audit_logs(evidence_id: str | None = None, *, db_path: str | Path | None = None) -> list[dict[str, Any]]:
    with get_connection(db_path) as connection:
        if evidence_id:
            rows = connection.execute("SELECT * FROM audit_logs WHERE evidence_id = ? ORDER BY timestamp DESC", (evidence_id,))
        else:
            rows = connection.execute("SELECT * FROM audit_logs ORDER BY timestamp DESC")
        return [dict(row) for row in rows]


def find_evidence_by_hash(sha256: str, *, db_path: str | Path | None = None) -> list[dict[str, Any]]:
    with get_connection(db_path) as connection:
        rows = connection.execute("SELECT evidence_id,file_name,file_path,sha256,created_at,integrity_status FROM evidence WHERE sha256 = ? ORDER BY created_at ASC", (sha256,))
        return [dict(row) for row in rows]


def list_evidence_folders(*, db_path: str | Path | None = None) -> list[dict[str, Any]]:
    with get_connection(db_path) as connection:
        rows = connection.execute("""SELECT f.folder_id,f.folder_name,f.source_reference,f.ingestion_type,
            f.created_at,COUNT(e.evidence_id) AS evidence_count,
            COUNT(DISTINCT e.case_id) AS case_count,
            GROUP_CONCAT(DISTINCT e.case_id) AS case_ids
            FROM evidence_folders f LEFT JOIN evidence e ON e.folder_id=f.folder_id
            GROUP BY f.folder_id ORDER BY f.created_at DESC""").fetchall()
        return [dict(row) for row in rows if row["evidence_count"]]


def get_evidence_folder(folder_id: str, *, db_path: str | Path | None = None) -> dict[str, Any] | None:
    with get_connection(db_path) as connection:
        row = connection.execute("""SELECT f.folder_id,f.folder_name,f.source_reference,f.ingestion_type,
            f.created_at,COUNT(e.evidence_id) AS evidence_count,
            COUNT(DISTINCT e.case_id) AS case_count,GROUP_CONCAT(DISTINCT e.case_id) AS case_ids
            FROM evidence_folders f LEFT JOIN evidence e ON e.folder_id=f.folder_id
            WHERE f.folder_id=? GROUP BY f.folder_id""", (folder_id,)).fetchone()
        return dict(row) if row else None


def delete_evidence_records(evidence_ids: list[str], *, operation: str, folder_id: str | None = None, initiated_by: str = "local_operator (unauthenticated)", db_path: str | Path | None = None) -> dict[str, Any]:
    """Atomically audit and remove authoritative/relational/lexical evidence data.

    Original files are intentionally preserved. FAISS files are repaired by the
    retrieval layer after this transaction and are guarded by index state.
    """
    from backend.retrieval.lexical import initialize_lexical_indexes
    from backend.retrieval.semantic import indexed_models

    initialize_lexical_indexes()
    models = indexed_models()
    with get_connection(db_path) as connection:
        ids = list(dict.fromkeys(evidence_ids))
        if not ids:
            raise ValueError("No evidence records were selected for deletion.")
        placeholders = ",".join("?" for _ in ids)
        rows = connection.execute(f"SELECT evidence_id,file_name,file_path,sha256,case_id,folder_id FROM evidence WHERE evidence_id IN ({placeholders})", ids).fetchall()
        if len(rows) != len(ids):
            raise ValueError("One or more selected evidence records no longer exist.")
        items = [dict(row) for row in rows]
        chunk_ids = [row[0] for row in connection.execute(f"SELECT chunk_id FROM chunks WHERE evidence_id IN ({placeholders})", ids)]
        event = {
            "operation": operation, "folder_id": folder_id, "initiated_by": initiated_by,
            "affected_count": len(items), "evidence": [
                {"evidence_id": item["evidence_id"], "sha256": item["sha256"], "case_id": item["case_id"], "file_name": item["file_name"]}
                for item in items
            ], "source_files_preserved": True,
        }
        connection.execute("INSERT INTO audit_logs(evidence_id,action,details,timestamp) VALUES(NULL,?,?,?)", (
            operation, json.dumps(event, ensure_ascii=False), _utc_now(),
        ))
        if models:
            connection.execute("""CREATE TABLE IF NOT EXISTS retrieval_index_state (
                model_name TEXT PRIMARY KEY,status TEXT NOT NULL,details TEXT NOT NULL DEFAULT '',updated_at TEXT NOT NULL)""")
            for model_name in models:
                connection.execute("INSERT OR REPLACE INTO retrieval_index_state VALUES (?,?,?,?)", (
                    model_name, "needs_repair", "Evidence deletion is being finalized; rebuild the dense index.", _utc_now(),
                ))
        chunk_placeholders = ",".join("?" for _ in chunk_ids)
        if chunk_ids:
            for start in range(0, len(chunk_ids), 400):
                batch = chunk_ids[start:start + 400]
                batch_marks = ",".join("?" for _ in batch)
                for table in ("retrieval_fts", "retrieval_trigram_fts", "retrieval_documents", "retrieval_indexes"):
                    connection.execute(f"DELETE FROM {table} WHERE chunk_id IN ({batch_marks})", batch)
                if "vector_mappings" in {r[0] for r in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}:
                    connection.execute(f"DELETE FROM vector_mappings WHERE chunk_id IN ({batch_marks})", batch)
            connection.execute(f"DELETE FROM chunks WHERE chunk_id IN ({chunk_placeholders})", chunk_ids)
        # Clean any legacy orphaned derived rows as well as the known chunks.
        for table in ("retrieval_fts", "retrieval_trigram_fts", "retrieval_documents"):
            connection.execute(f"DELETE FROM {table} WHERE chunk_id NOT IN (SELECT chunk_id FROM chunks)")
        connection.execute(f"DELETE FROM extractions WHERE evidence_id IN ({placeholders})", ids)
        connection.execute(f"DELETE FROM evidence WHERE evidence_id IN ({placeholders})", ids)
        if folder_id:
            connection.execute("DELETE FROM evidence_folders WHERE folder_id=? AND NOT EXISTS (SELECT 1 FROM evidence WHERE folder_id=?)", (folder_id, folder_id))
        if operation == "all_evidence_cleared":
            connection.execute("DELETE FROM evidence_folders WHERE NOT EXISTS (SELECT 1 FROM evidence WHERE evidence.folder_id=evidence_folders.folder_id)")
        return {"deleted_count": len(items), "chunk_count": len(chunk_ids), "evidence": items}
