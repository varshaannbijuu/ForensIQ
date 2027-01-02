
from pathlib import Path
import logging
import uuid

from backend.evidence.hash_verifier import calculate_sha256
from backend.evidence.file_classifier import identify_file
from backend.evidence.metadata_extractor import extract_metadata
from backend.evidence.file_parser import extract_content

from backend.evidence.evidence_registry import (
    register_evidence,
    add_audit_log,
    find_evidence_by_hash,
)

logger = logging.getLogger("forensiq.scanner")


def scan_folder(folder_path: str) -> dict:
    """
    Recursively scan an evidence folder.

    Original evidence is never modified.
    Each successfully processed file is registered
    in the local SQLite evidence database.
    """

    root = Path(folder_path).resolve()
    folder_id = uuid.uuid5(uuid.NAMESPACE_URL, f"forensiq:scan-folder:{root}").hex

    if not root.exists() or not root.is_dir():
        return {
            "status": "failed",
            "error": "Evidence folder does not exist",
            "files_found": 0,
            "files_processed": 0,
            "files_failed": 0,
            "results": []
        }

    results = []

    files_found = 0
    files_processed = 0
    files_failed = 0

    # Recursively discover files.
    for path in root.rglob("*"):

        # Do not follow symbolic links.
        if path.is_symlink() or not path.is_file():
            continue

        files_found += 1

        try:
            # Calculate SHA-256.
            file_hash = calculate_sha256(str(path))

            existing = find_evidence_by_hash(file_hash)
            if existing:
                results.append({
                    "evidence_id": existing[0]["evidence_id"],
                    "file_name": path.name,
                    "relative_path": str(path.relative_to(root)),
                    "sha256": file_hash,
                    "status": "duplicate",
                })
                continue

            # Identify actual file type.
            classification = identify_file(str(path))

            # Extract filesystem metadata.
            metadata = extract_metadata(str(path))

            # Extract readable content where supported.
            extraction = extract_content(str(path))

            # Register evidence in SQLite.
            evidence_id = register_evidence(
                file_path=str(path),
                sha256=file_hash,
                file_type=classification,
                metadata=metadata,
                extraction=extraction,
                folder_id=folder_id,
                folder_name=root.name or str(root),
                folder_source_reference=str(root),
                folder_ingestion_type="authorized_scan",
                relative_path=str(path.relative_to(root)),
            )

            # Record successful processing.
            add_audit_log(
                evidence_id,
                "folder_scan",
                f"Processed file: {path.name}"
            )

            files_processed += 1

            results.append({
                "evidence_id": evidence_id,
                "file_name": path.name,
                "relative_path": str(path.relative_to(root)),
                "sha256": file_hash,
                "classification": classification,
                "extraction_status": extraction.get(
                    "extraction_status"
                ),
                "status": "success"
            })

        except Exception:
            logger.exception("Folder scan item failed")

            files_failed += 1

            results.append({
                "file_name": path.name,
                "relative_path": str(path.relative_to(root)),
                "status": "failed",
                "error": "File could not be processed."
            })

    return {
        "status": "success",
        "folder": str(root),
        "files_found": files_found,
        "files_processed": files_processed,
        "files_failed": files_failed,
        "results": results
    }


if __name__ == "__main__":

    import sys
    import json

    if len(sys.argv) != 2:
        print(
            "Usage: python evidence_scanner.py <folder_path>"
        )
        raise SystemExit(1)

    result = scan_folder(sys.argv[1])

    print("\nFORENSIQ FOLDER SCAN RESULT")
    print("---------------------------")

    print(json.dumps(result, indent=4, ensure_ascii=False))
