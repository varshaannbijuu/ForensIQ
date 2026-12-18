
import uuid
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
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
)
from backend.evidence.evidence_scanner import scan_folder


app = FastAPI(
    title="ForensIQ API",
    description="Evidence Management and Integrity API",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR = Path("data/incoming")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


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


@app.post("/api/upload")
async def upload_evidence(file: UploadFile = File(...)):
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")

    original_name = Path(file.filename).name

    if original_name in ("", ".", ".."):
        raise HTTPException(status_code=400, detail="Invalid filename")

    stored_name = f"{uuid.uuid4().hex}_{original_name}"
    destination = UPLOAD_DIR / stored_name
    evidence_id = None

    try:
        # Save uploaded file
        with destination.open("wb") as output:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                output.write(chunk)

        # Calculate SHA-256
        file_hash = calculate_sha256(str(destination))

        # Detect duplicate content
        duplicates = find_evidence_by_hash(file_hash)

        if duplicates:
            existing_id = duplicates[0]["evidence_id"]

            add_audit_log(
                existing_id,
                "duplicate_upload_detected",
                f"Duplicate content uploaded as {original_name}; SHA-256: {file_hash}",
            )

            return {
                "status": "duplicate",
                "duplicate_detected": True,
                "message": "This file content already exists in the evidence database.",
                "uploaded_file_name": original_name,
                "uploaded_sha256": file_hash,
                "existing_records": duplicates,
                "note": (
                    "The uploaded copy has been retained in the incoming folder "
                    "but was not registered as new evidence."
                ),
            }

        # Classify file
        classification = identify_file(str(destination))

        # Extract metadata
        metadata = extract_metadata(str(destination))

        # Extract content
        extraction = extract_content(str(destination))

        # Register evidence
        evidence_id = register_evidence(
            file_path=str(destination.resolve()),
            sha256=file_hash,
            file_type=classification,
            metadata=metadata,
            extraction=extraction,
        )

        # Add audit log
        add_audit_log(
            evidence_id,
            "file_upload",
            f"Uploaded and processed {original_name}",
        )

        return {
            "status": "success",
            "duplicate_detected": False,
            "evidence_id": evidence_id,
            "file_name": original_name,
            "sha256": file_hash,
            "classification": classification,
            "metadata": metadata,
            "extraction": extraction,
        }

    except Exception as error:
        if evidence_id is None and destination.exists():
            destination.unlink()

        raise HTTPException(status_code=500, detail=str(error))

    finally:
        await file.close()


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

    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error))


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
            raise HTTPException(status_code=404, detail="Evidence not found")

        return dict(row)

    except HTTPException:
        raise

    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error))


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
            raise HTTPException(status_code=404, detail="Evidence not found")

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
                message = "The file matches its stored SHA-256 baseline."
            else:
                integrity_status = "modified"
                message = "The file does not match its stored SHA-256 baseline."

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
            f"Verification result: {integrity_status}. Current SHA-256: {current_hash}",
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

    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error))


@app.post("/api/scan")
def scan_folder_endpoint(folder_path: str):
    try:
        folder = Path(folder_path)

        if not folder.exists() or not folder.is_dir():
            raise HTTPException(
                status_code=400,
                detail="The specified folder does not exist.",
            )

        return scan_folder(str(folder))

    except HTTPException:
        raise

    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error))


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

    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error))
