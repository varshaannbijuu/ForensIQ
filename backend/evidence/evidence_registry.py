
import sqlite3
import json
import uuid

from pathlib import Path
from datetime import datetime, timezone


DATABASE_PATH = Path("data/forensiq.db")


def get_connection():
    """Create a connection to the local evidence database."""

    DATABASE_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    connection = sqlite3.connect(DATABASE_PATH)

    connection.row_factory = sqlite3.Row

    return connection


def initialize_database():
    """Create evidence and audit log tables."""

    with get_connection() as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS evidence (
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
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS audit_logs (
                log_id INTEGER PRIMARY KEY AUTOINCREMENT,
                evidence_id TEXT,
                action TEXT NOT NULL,
                details TEXT,
                timestamp TEXT NOT NULL,
                FOREIGN KEY(evidence_id)
                REFERENCES evidence(evidence_id)
            )
        """)


def register_evidence(
    file_path,
    sha256,
    file_type,
    metadata,
    extraction
):
    """Store processed evidence information."""

    path = Path(file_path)

    evidence_id = str(uuid.uuid4())

    timestamp = datetime.now(
        timezone.utc
    ).isoformat()

    with get_connection() as connection:

        connection.execute("""
            INSERT INTO evidence (
                evidence_id,
                file_name,
                file_path,
                file_size,
                sha256,
                file_type,
                metadata,
                extracted_content,
                extraction_status,
                integrity_status,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            evidence_id,
            path.name,
            str(path.resolve()),
            path.stat().st_size,
            sha256,
            json.dumps(file_type, ensure_ascii=False),
            json.dumps(metadata, ensure_ascii=False),
            extraction.get("content"),
            extraction.get("extraction_status"),
            "baseline_recorded",
            timestamp
        ))

        connection.execute("""
            INSERT INTO audit_logs (
                evidence_id,
                action,
                details,
                timestamp
            )
            VALUES (?, ?, ?, ?)
        """, (
            evidence_id,
            "evidence_registered",
            "Evidence metadata, hash and extraction result recorded",
            timestamp
        ))

    return evidence_id


def list_evidence():
    """Return all registered evidence records."""

    with get_connection() as connection:

        rows = connection.execute("""
            SELECT * FROM evidence
            ORDER BY created_at DESC
        """).fetchall()

        return [dict(row) for row in rows]


def get_evidence(evidence_id):
    """Retrieve one evidence record."""

    with get_connection() as connection:

        row = connection.execute("""
            SELECT * FROM evidence
            WHERE evidence_id = ?
        """, (evidence_id,)).fetchone()

        return dict(row) if row else None


def add_audit_log(evidence_id, action, details):
    """Record an evidence processing action."""

    timestamp = datetime.now(
        timezone.utc
    ).isoformat()

    with get_connection() as connection:

        connection.execute("""
            INSERT INTO audit_logs (
                evidence_id,
                action,
                details,
                timestamp
            )
            VALUES (?, ?, ?, ?)
        """, (
            evidence_id,
            action,
            details,
            timestamp
        ))


def get_audit_logs(evidence_id=None):
    """Retrieve audit logs."""

    with get_connection() as connection:

        if evidence_id:

            rows = connection.execute("""
                SELECT * FROM audit_logs
                WHERE evidence_id = ?
                ORDER BY timestamp DESC
            """, (evidence_id,)).fetchall()

        else:

            rows = connection.execute("""
                SELECT * FROM audit_logs
                ORDER BY timestamp DESC
            """).fetchall()

        return [dict(row) for row in rows]

def find_evidence_by_hash(sha256: str):
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT evidence_id, file_name, file_path, sha256,
                   created_at, integrity_status
            FROM evidence
            WHERE sha256 = ?
            ORDER BY created_at ASC
            """,
            (sha256,),
        ).fetchall()

    return [dict(row) for row in rows]
