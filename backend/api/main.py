
import uuid
import json
import os
import logging
import threading
import time
from pathlib import Path, PurePosixPath

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware

from backend.evidence.hash_verifier import calculate_sha256
from backend.evidence.file_classifier import identify_file
from backend.evidence.metadata_extractor import extract_metadata
from backend.evidence.file_parser import extract_content
from backend.evidence.evidence_registry import (
    initialize_database,
    register_evidence,
    add_audit_log,
    get_connection,
    find_evidence_by_hash,
    create_case,
    list_cases,
    get_evidence,
    get_extractions,
    get_chunks,
    list_evidence_folders,
    get_evidence_folder,
    delete_evidence_records,
)
from backend.schemas import (
    CaseRecord,
    EvidenceChunkContract,
    EvidenceRecord,
    ExtractionRecord,
    ChunkRecord,
)
from backend.retrieval.lexical import rebuild_lexical_indexes
from backend.retrieval.hybrid import search_hybrid
from backend.retrieval.semantic import RetrievalUnavailable, rebuild_vector_index
from backend.evidence.evidence_scanner import scan_folder


app = FastAPI(
    title="ForensIQ API",
    description="Evidence Management and Integrity API",
    version="1.1.0",
)
logger = logging.getLogger("forensiq.api")

_cors_origins = [origin.strip() for origin in os.getenv("FORENSIQ_CORS_ORIGINS", "http://localhost:5173").split(",") if origin.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR = Path("data/incoming")
MAX_UPLOAD_BYTES = int(os.getenv("FORENSIQ_MAX_UPLOAD_BYTES", str(512 * 1024 * 1024)))
MAX_FOLDER_BYTES = int(os.getenv("FORENSIQ_MAX_FOLDER_BYTES", str(2 * 1024 * 1024 * 1024)))
MAX_FOLDER_FILES = int(os.getenv("FORENSIQ_MAX_FOLDER_FILES", "1000"))
SCAN_ROOTS = tuple(Path(value).expanduser().resolve() for value in os.getenv("FORENSIQ_SCAN_ROOTS", "").split(os.pathsep) if value.strip())
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# Uploads run in worker threads so the API stays responsive. Ingestion is still
# one file at a time, which keeps the SHA-256 duplicate check race-free.
_INGEST_LOCK = threading.Lock()
_UPLOAD_PROGRESS: dict[str, dict] = {}
_MAX_TRACKED_UPLOADS = 50


def _report_progress(upload_id: str | None, **fields) -> None:
    """Publish transient folder-upload progress; never part of evidence records."""
    if not upload_id:
        return
    previous = _UPLOAD_PROGRESS.pop(upload_id, {})
    _UPLOAD_PROGRESS[upload_id] = {**previous, **fields}
    while len(_UPLOAD_PROGRESS) > _MAX_TRACKED_UPLOADS:
        _UPLOAD_PROGRESS.pop(next(iter(_UPLOAD_PROGRESS)))


@app.on_event("startup")
def startup_event():
    initialize_database()
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


@app.get("/api/health")
def health_check():
    return {
        "status": "online",
        "message": "ForensIQ API is running",
    }


@app.post("/api/search/rebuild")
def rebuild_search_index():
    try:
        return {"status": "ready", **rebuild_lexical_indexes()}
    except Exception:
        logger.exception("Lexical index rebuild failed")
        raise HTTPException(status_code=500, detail="Could not rebuild the local search index.")


@app.post("/api/search/rebuild-vectors")
def rebuild_vector_search_index(payload: dict | None = None):
    model = (payload or {}).get("model", "bge-m3")
    try:
        return {"status": "ready", **rebuild_vector_index(model)}
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except RetrievalUnavailable as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except Exception:
        logger.exception("Vector index rebuild failed")
        raise HTTPException(status_code=500, detail="Could not rebuild the local vector index.")


@app.post("/api/search")
def search_evidence(payload: dict):
    query = payload.get("query")
    limit = payload.get("limit", 10)
    if not isinstance(query, str) or not query.strip():
        raise HTTPException(status_code=422, detail="query must be a non-empty string.")
    if isinstance(limit, bool) or not isinstance(limit, int):
        raise HTTPException(status_code=422, detail="limit must be an integer from 1 to 50.")
    mode = payload.get("ranking", "rrf")
    weights = payload.get("weights")
    case_id = payload.get("case_id")
    all_cases = payload.get("all_cases", False)
    if not isinstance(all_cases, bool) or (case_id is not None and not isinstance(case_id, str)):
        raise HTTPException(status_code=422, detail="case_id must be a string and all_cases must be a boolean.")
    if all_cases and case_id is not None:
        raise HTTPException(status_code=422, detail="Choose a case or all_cases, not both.")
    if case_id:
        with get_connection() as connection:
            if not connection.execute("SELECT 1 FROM cases WHERE case_id=?", (case_id,)).fetchone():
                raise HTTPException(status_code=404, detail="Case not found.")
    if weights is not None and not isinstance(weights, dict):
        raise HTTPException(status_code=422, detail="weights must be an object.")
    try:
        results = search_hybrid(query, limit, mode, weights, case_id=case_id, all_cases=all_cases)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except Exception:
        logger.exception("Evidence search failed")
        raise HTTPException(status_code=500, detail="Local evidence search failed.")
    return {"status": "completed", "query": query, **results}


@app.get("/api/upload-progress/{upload_id}")
async def get_upload_progress(upload_id: str):
    progress = _UPLOAD_PROGRESS.get(upload_id)
    if progress is None:
        raise HTTPException(status_code=404, detail="No progress recorded for this upload.")
    return progress


def index_ingested_evidence(context: str) -> dict:
    """Refresh derived indexes once for everything registered so far.

    Dense failure is reported as a branch status and never rolls back the
    original or extracted evidence. Unchanged chunks keep their stored vectors.
    """
    lexical_status = "unavailable"
    dense_status = "unavailable"
    try:
        lexical_status = str(rebuild_lexical_indexes()["indexed_chunks"])
    except Exception:
        logger.exception("Automatic lexical indexing failed for %s", context)
    try:
        from backend.retrieval.semantic import rebuild_vector_index
        dense_status = str(rebuild_vector_index(reuse_vectors=True).get("indexed_chunks", 0))
    except RetrievalUnavailable as error:
        dense_status = f"unavailable: {error}"
    except Exception:
        logger.exception("Automatic dense indexing failed for %s", context)
        dense_status = "unavailable: index build failed"
    return {"lexical": lexical_status, "dense": dense_status}


def process_evidence_file(destination: Path, original_name: str, case_id: str | None = None):
    """Ingest and immediately index one evidence file."""
    result = ingest_evidence_file(destination, original_name, case_id)
    if result["status"] == "success":
        result["retrieval_indexing"] = index_ingested_evidence(result["evidence_id"])
    return result


def ingest_evidence_file(destination: Path, original_name: str, case_id: str | None = None, **folder_fields):
    with _INGEST_LOCK:
        return _ingest_evidence_file(destination, original_name, case_id, **folder_fields)


def _ingest_evidence_file(destination: Path, original_name: str, case_id: str | None = None, *, folder_id: str | None = None, folder_name: str | None = None, folder_source_reference: str | None = None, relative_path: str | None = None, folder_ingestion_type: str = "upload"):
    """Hash, classify, extract and register one evidence file."""

    file_hash = calculate_sha256(str(destination))

    duplicates = find_evidence_by_hash(file_hash)

    if duplicates:
        existing_id = duplicates[0]["evidence_id"]

        add_audit_log(
            existing_id,
            "duplicate_upload_detected",
            f"Duplicate content uploaded as {original_name}; "
            f"SHA-256: {file_hash}",
        )

        return {
            "status": "duplicate",
            "file_name": original_name,
            "sha256": file_hash,
            "existing_records": duplicates,
        }

    classification = identify_file(str(destination))
    metadata = extract_metadata(str(destination))
    metadata["file_name"] = original_name
    extraction = extract_content(str(destination))

    evidence_id = register_evidence(
        file_path=str(destination.resolve()),
        sha256=file_hash,
        file_type=classification,
        metadata=metadata,
        extraction=extraction,
        case_id=case_id,
        source_reference=original_name,
        original_filename=original_name,
        folder_id=folder_id,
        folder_name=folder_name,
        folder_source_reference=folder_source_reference,
        folder_ingestion_type=folder_ingestion_type,
        relative_path=relative_path,
    )

    add_audit_log(
        evidence_id,
        "file_upload",
        f"Uploaded and processed {original_name}",
    )

    return {
        "status": "success",
        "evidence_id": evidence_id,
        "file_name": original_name,
        "sha256": file_hash,
        "classification": classification,
        "metadata": metadata,
        "extraction": extraction,
    }


@app.post("/api/upload")
async def upload_evidence(file: UploadFile = File(...), case_id: str | None = Form(default=None)):
    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="No filename provided",
        )

    original_name = Path(file.filename).name

    if original_name in ("", ".", ".."):
        raise HTTPException(
            status_code=400,
            detail="Invalid filename",
        )

    stored_name = f"{uuid.uuid4().hex}_{original_name}"
    destination = UPLOAD_DIR / stored_name
    total_bytes = 0

    try:
        with destination.open("wb") as output:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > MAX_UPLOAD_BYTES:
                    raise HTTPException(status_code=413, detail="File exceeds the configured upload limit.")
                output.write(chunk)

        result = await run_in_threadpool(process_evidence_file, destination, original_name, case_id)
        if result["status"] == "success":
            destination.chmod(destination.stat().st_mode & ~0o222)

        if result["status"] == "duplicate":
            result.update({
                "duplicate_detected": True,
                "message": (
                    "This file content already exists "
                    "in the evidence database."
                ),
                "uploaded_file_name": original_name,
                "uploaded_sha256": result["sha256"],
                "note": (
                    "The uploaded copy has been retained "
                    "in the incoming folder but was not "
                    "registered as new evidence."
                ),
            })
            return result

        result["duplicate_detected"] = False
        return result

    except HTTPException:
        if destination.exists():
            destination.chmod(destination.stat().st_mode | 0o200)
            destination.unlink()
        raise
    except Exception:
        if destination.exists():
            destination.chmod(destination.stat().st_mode | 0o200)
            destination.unlink()

        logger.exception("Evidence upload processing failed")
        raise HTTPException(status_code=500, detail="Evidence upload processing failed.")

    finally:
        await file.close()


def _folder_item_error(error: Exception) -> str:
    """Explain a per-file failure without exposing internal paths."""
    if isinstance(error, ValueError) and str(error) in {"Invalid relative file path.", "Drive paths are not allowed."}:
        return str(error)
    if isinstance(error, PermissionError):
        return "Access to the stored file was denied."
    if isinstance(error, OSError):
        return "The file could not be written or read (check its name, path length and free disk space)."
    return f"File could not be processed ({type(error).__name__}). See the backend log."


@app.post("/api/upload-folder")
async def upload_folder(
    files: list[UploadFile] = File(...),
    relative_paths: list[str] = Form(...),
    case_id: str | None = Form(default=None),
    upload_id: str | None = Form(default=None, max_length=64),
):
    if not files:
        raise HTTPException(
            status_code=400,
            detail="No files were provided.",
        )

    if len(files) != len(relative_paths):
        raise HTTPException(
            status_code=400,
            detail="File paths do not match uploaded files.",
        )
    if len(files) > MAX_FOLDER_FILES:
        raise HTTPException(status_code=413, detail="Folder exceeds the configured file-count limit.")
    declared_sizes = [uploaded_file.size for uploaded_file in files]
    if any(size is not None and size > MAX_UPLOAD_BYTES for size in declared_sizes):
        raise HTTPException(status_code=413, detail="A folder file exceeds the configured individual upload limit.")
    known_total = sum(size for size in declared_sizes if size is not None)
    if known_total > MAX_FOLDER_BYTES:
        raise HTTPException(status_code=413, detail="Folder exceeds the configured total-size limit.")

    folder_id = uuid.uuid4().hex
    folder_destination = UPLOAD_DIR / f"folder_{folder_id}"
    folder_destination.mkdir(parents=True, exist_ok=True)

    processed = []
    duplicates = []
    failed = []
    total_bytes = 0
    # Direct (non-HTTP) callers receive the Form default object, not a string.
    upload_id = upload_id if isinstance(upload_id, str) else None
    _report_progress(upload_id, phase="extracting", files_total=len(files), files_done=0, current_file=None)

    async def index_batch():
        """Index the whole batch once; later files never re-embed earlier ones."""
        if not processed:
            return None
        _report_progress(upload_id, phase="indexing", current_file=None)
        status = await run_in_threadpool(index_ingested_evidence, f"folder {folder_id}")
        for item in processed:
            item["retrieval_indexing"] = status
        return status

    try:
        for position, (uploaded_file, relative_path) in enumerate(zip(files, relative_paths)):
            _report_progress(upload_id, files_done=position, current_file=PurePosixPath(relative_path.replace("\\", "/")).name)
            destination = None
            file_bytes = 0

            try:
                normalized_path = relative_path.replace("\\", "/")
                safe_path = PurePosixPath(normalized_path)

                if (
                    safe_path.is_absolute()
                    or ".." in safe_path.parts
                    or not safe_path.parts
                ):
                    raise ValueError("Invalid relative file path.")

                if ":" in safe_path.parts[0]:
                    raise ValueError("Drive paths are not allowed.")

                destination = folder_destination.joinpath(
                    *safe_path.parts
                )

                destination.parent.mkdir(
                    parents=True,
                    exist_ok=True,
                )

                with destination.open("wb") as output:
                    while True:
                        chunk = await uploaded_file.read(1024 * 1024)
                        if not chunk:
                            break
                        file_bytes += len(chunk)
                        total_bytes += len(chunk)
                        if file_bytes > MAX_UPLOAD_BYTES:
                            raise HTTPException(status_code=413, detail="A folder file exceeds the configured individual upload limit.")
                        if total_bytes > MAX_FOLDER_BYTES:
                            raise HTTPException(status_code=413, detail="Folder exceeds the configured total-size limit.")
                        output.write(chunk)

                result = await run_in_threadpool(
                    ingest_evidence_file,
                    destination,
                    safe_path.name,
                    case_id,
                    folder_id=folder_id,
                    folder_name=safe_path.parts[0] if len(safe_path.parts) > 1 else f"Uploaded folder {folder_id[:8]}",
                    folder_source_reference=str(folder_destination.resolve()),
                    relative_path=str(safe_path),
                )
                if result["status"] == "success":
                    destination.chmod(destination.stat().st_mode & ~0o222)

                result["relative_path"] = str(safe_path)

                if result["status"] == "duplicate":
                    duplicates.append(result)
                else:
                    processed.append(result)

            except HTTPException:
                if destination and destination.exists():
                    destination.chmod(destination.stat().st_mode | 0o200)
                    destination.unlink()
                raise
            except Exception as error:
                logger.exception("A folder upload item failed")
                failed.append({
                    "file_name": uploaded_file.filename,
                    "relative_path": relative_path,
                    "error": _folder_item_error(error),
                })

                if destination and destination.exists():
                    destination.unlink()

            finally:
                await uploaded_file.close()

        _report_progress(upload_id, files_done=len(files))
        indexing = await index_batch()
        _report_progress(upload_id, phase="completed")

        return {
            "status": "completed",
            "folder_id": folder_id,
            "retrieval_indexing": indexing,
            "files_processed": len(processed),
            "duplicates_detected": len(duplicates),
            "files_failed": len(failed),
            "processed_files": processed,
            "duplicates": duplicates,
            "failed_files": failed,
        }

    except HTTPException:
        # Files registered before the limit was hit remain evidence: index them.
        await index_batch()
        _report_progress(upload_id, phase="failed")
        raise
    except Exception:
        _report_progress(upload_id, phase="failed")
        logger.exception("Folder upload processing failed")
        raise HTTPException(status_code=500, detail="Folder upload processing failed.")


@app.get("/api/evidence")
def get_all_evidence():
    try:
        with get_connection() as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM evidence
                ORDER BY created_at DESC
                """
            ).fetchall()

        return [dict(row) for row in rows]

    except Exception:
        raise HTTPException(status_code=500, detail="Could not retrieve evidence records.")


@app.get("/api/folders")
def get_evidence_folders_endpoint():
    return list_evidence_folders()


@app.get("/api/folders/{folder_id}")
def get_evidence_folder_endpoint(folder_id: str):
    folder = get_evidence_folder(folder_id)
    if not folder or not folder["evidence_count"]:
        raise HTTPException(status_code=404, detail="Evidence folder not found.")
    return folder


def _complete_evidence_deletion(evidence_ids: list[str], *, operation: str, folder_id: str | None = None):
    from backend.retrieval.lexical import rebuild_lexical_indexes
    from backend.retrieval.semantic import indexed_models, set_index_status

    models = indexed_models()
    deleted = delete_evidence_records(evidence_ids, operation=operation, folder_id=folder_id)
    try:
        lexical = rebuild_lexical_indexes()
    except Exception as error:
        logger.exception("Lexical repair failed after %s", operation)
        raise HTTPException(status_code=503, detail="Evidence records were removed and audited, but lexical index repair failed. Retry index rebuild before searching.") from error

    dense = {}
    failed = {}
    for model_name in models:
        try:
            dense[model_name] = rebuild_vector_index(model_name)
        except Exception as error:
            logger.exception("Dense index repair failed for %s", model_name)
            set_index_status(model_name, "needs_repair", f"Evidence deletion completed; dense index rebuild failed: {error}")
            failed[model_name] = str(error)
    if failed:
        raise HTTPException(status_code=503, detail={
            "message": "Evidence records were removed and audited, but one or more dense indexes need repair. Stale dense results are blocked.",
            "deleted_count": deleted["deleted_count"], "dense_index_repair": failed,
        })
    return {"status": "completed", "deleted_count": deleted["deleted_count"],
            "deleted_chunks": deleted["chunk_count"], "source_files_preserved": True,
            "lexical_index": lexical, "dense_indexes": dense}


@app.post("/api/folders/{folder_id}/delete")
def delete_folder_endpoint(folder_id: str, payload: dict):
    folder = get_evidence_folder(folder_id)
    if not folder or not folder["evidence_count"]:
        raise HTTPException(status_code=404, detail="Evidence folder not found.")
    expected = f"DELETE FOLDER {folder_id} ({folder['evidence_count']})"
    if payload.get("confirm") != expected:
        raise HTTPException(status_code=422, detail=f"Type exactly: {expected}")
    with get_connection() as connection:
        evidence_ids = [row[0] for row in connection.execute("SELECT evidence_id FROM evidence WHERE folder_id=? ORDER BY evidence_id", (folder_id,))]
    return _complete_evidence_deletion(evidence_ids, operation="folder_evidence_deleted", folder_id=folder_id)


@app.post("/api/evidence/{evidence_id}/delete")
def delete_single_evidence_endpoint(evidence_id: str, payload: dict):
    row = get_evidence(evidence_id)
    if not row:
        raise HTTPException(status_code=404, detail="Evidence not found.")
    expected = f"DELETE EVIDENCE {evidence_id}"
    if payload.get("confirm") != expected:
        raise HTTPException(status_code=422, detail=f"Type exactly: {expected}")
    return _complete_evidence_deletion([evidence_id], operation="evidence_deleted", folder_id=row.get("folder_id"))


@app.post("/api/evidence/clear")
def clear_all_evidence_endpoint(payload: dict):
    with get_connection() as connection:
        rows = connection.execute("SELECT evidence_id FROM evidence ORDER BY evidence_id").fetchall()
    expected = f"CLEAR ALL EVIDENCE ({len(rows)})"
    if payload.get("confirm") != expected:
        raise HTTPException(status_code=422, detail=f"Type exactly: {expected}")
    if not rows:
        return {"status": "already_empty", "deleted_count": 0, "source_files_preserved": True}
    return _complete_evidence_deletion([row["evidence_id"] for row in rows], operation="all_evidence_cleared")


@app.post("/api/cases", response_model=CaseRecord, status_code=201)
def create_case_endpoint(payload: dict):
    try:
        record = create_case(
            payload.get("case_name", ""),
            payload.get("case_description", ""),
            payload.get("case_status", "open"),
        )
        return record
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except Exception:
        raise HTTPException(status_code=500, detail="Could not create case.")


@app.get("/api/cases", response_model=list[CaseRecord])
def get_cases_endpoint():
    return list_cases()


@app.get("/api/cases/{case_id}/evidence", response_model=list[EvidenceRecord])
def get_case_evidence_endpoint(case_id: str):
    try:
        with get_connection() as connection:
            exists = connection.execute("SELECT 1 FROM cases WHERE case_id = ?", (case_id,)).fetchone()
        if not exists:
            raise HTTPException(status_code=404, detail="Case not found.")
        return [_evidence_contract(row) for row in _list_evidence_for_case(case_id)]
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=500, detail="Could not retrieve case evidence.")


def _list_evidence_for_case(case_id: str):
    with get_connection() as connection:
        return [dict(row) for row in connection.execute("SELECT * FROM evidence WHERE case_id = ? ORDER BY created_at DESC", (case_id,))]


def _evidence_contract(row: dict):
    file_type = row.get("detected_file_type")
    if not file_type and row.get("file_type"):
        try:
            file_type = json.loads(row["file_type"]).get("actual_extension")
        except (TypeError, json.JSONDecodeError, AttributeError):
            file_type = None
    return {
        "evidence_id": row["evidence_id"], "case_id": row.get("case_id"),
        "original_filename": row.get("file_name", ""),
        "source_reference": row.get("source_reference") or row.get("file_name", ""),
        "stored_path": row.get("file_path", ""), "detected_file_type": file_type,
        "declared_file_extension": row.get("declared_file_extension"),
        "file_size": row.get("file_size") or 0, "sha256": row.get("sha256") or "",
        "acquisition_timestamp": row.get("acquisition_timestamp"),
        "ingestion_timestamp": row.get("created_at", ""),
        "processing_status": row.get("processing_status") or row.get("extraction_status") or "unknown",
    }


@app.get("/api/evidence/{evidence_id}/extractions", response_model=list[ExtractionRecord])
def get_evidence_extractions_endpoint(evidence_id: str):
    if not get_evidence(evidence_id):
        raise HTTPException(status_code=404, detail="Evidence not found.")
    records = []
    for row in get_extractions(evidence_id):
        metadata = row.get("extraction_metadata") or "{}"
        records.append({**row, "extraction_metadata": json.loads(metadata)})
    return records


@app.get("/api/evidence/{evidence_id}/chunks", response_model=list[ChunkRecord])
def get_evidence_chunks_endpoint(evidence_id: str):
    if not get_evidence(evidence_id):
        raise HTTPException(status_code=404, detail="Evidence not found.")
    return get_chunks(evidence_id)


@app.get("/api/evidence/{evidence_id}/provenance")
def get_evidence_provenance_endpoint(evidence_id: str):
    evidence_row = get_evidence(evidence_id)
    if not evidence_row:
        raise HTTPException(status_code=404, detail="Evidence not found.")
    evidence = EvidenceRecord.model_validate(_evidence_contract(evidence_row))
    envelopes = []
    for extraction_row in get_extractions(evidence_id):
        extraction = ExtractionRecord.model_validate({
            **extraction_row,
            "extraction_metadata": json.loads(extraction_row.get("extraction_metadata") or "{}"),
        })
        for chunk_row in get_chunks(evidence_id):
            if chunk_row["extraction_id"] == extraction.extraction_id:
                envelopes.append(EvidenceChunkContract(
                    evidence=evidence, extraction=extraction,
                    chunk=ChunkRecord.model_validate(chunk_row),
                ).model_dump())
    return {
        "contract_version": "1.0",
        "evidence_id": evidence_id,
        "evidence": evidence.model_dump(),
        "chunks": envelopes,
    }


@app.get("/api/evidence/{evidence_id}")
def get_evidence_details(evidence_id: str):
    try:
        with get_connection() as connection:
            row = connection.execute(
                """
                SELECT *
                FROM evidence
                WHERE evidence_id = ?
                """,
                (evidence_id,),
            ).fetchone()

        if row is None:
            raise HTTPException(
                status_code=404,
                detail="Evidence not found",
            )

        return dict(row)

    except HTTPException:
        raise

    except Exception:
        logger.exception("Evidence listing failed")
        raise HTTPException(status_code=500, detail="Could not retrieve evidence records.")


@app.post("/api/evidence/{evidence_id}/verify")
def verify_evidence(evidence_id: str):
    try:
        with get_connection() as connection:
            row = connection.execute(
                """
                SELECT evidence_id, file_path, sha256
                FROM evidence
                WHERE evidence_id = ?
                """,
                (evidence_id,),
            ).fetchone()

        if row is None:
            raise HTTPException(
                status_code=404,
                detail="Evidence not found",
            )

        file_path = Path(row["file_path"])
        stored_hash = row["sha256"]

        if not file_path.exists():
            integrity_status = "unavailable"
            current_hash = None
            message = "The evidence file could not be found."
        else:
            current_hash = calculate_sha256(str(file_path))

            if current_hash == stored_hash:
                integrity_status = "unchanged"
                message = (
                    "The file matches its stored SHA-256 baseline."
                )
            else:
                integrity_status = "modified"
                message = (
                    "The file does not match its stored SHA-256 baseline."
                )

        with get_connection() as connection:
            connection.execute(
                """
                UPDATE evidence
                SET integrity_status = ?
                WHERE evidence_id = ?
                """,
                (integrity_status, evidence_id),
            )

        add_audit_log(
            evidence_id,
            "integrity_verification",
            f"Verification result: {integrity_status}. "
            f"Current SHA-256: {current_hash}",
        )

        return {
            "evidence_id": evidence_id,
            "integrity_status": integrity_status,
            "stored_sha256": stored_hash,
            "current_sha256": current_hash,
            "message": message,
            "note": (
                "A matching hash confirms that the current file matches "
                "the stored baseline. It does not by itself prove authenticity."
            ),
        }

    except HTTPException:
        raise

    except Exception:
        logger.exception("Evidence integrity verification failed")
        raise HTTPException(status_code=500, detail="Evidence integrity verification failed.")


@app.post("/api/scan")
def scan_folder_endpoint(folder_path: str):
    try:
        folder = Path(folder_path)

        if not folder.exists() or not folder.is_dir():
            raise HTTPException(
                status_code=400,
                detail="The specified folder does not exist.",
            )

        resolved = folder.resolve()
        if not SCAN_ROOTS or not any(resolved == root or root in resolved.parents for root in SCAN_ROOTS):
            raise HTTPException(status_code=403, detail="Folder scanning is not enabled for this location.")

        return scan_folder(str(folder))

    except HTTPException:
        raise

    except Exception:
        logger.exception("Folder scan failed")
        raise HTTPException(status_code=500, detail="Folder scan failed.")


@app.get("/api/history")
def get_history():
    try:
        with get_connection() as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM audit_logs
                ORDER BY timestamp DESC
                """
            ).fetchall()

        return [dict(row) for row in rows]

    except Exception:
        logger.exception("Audit history retrieval failed")
        raise HTTPException(status_code=500, detail="Could not retrieve audit history.")
