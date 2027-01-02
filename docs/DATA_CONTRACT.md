# ForensIQ shared data contract

**Contract version:** `1.0` (`backend.schemas.contracts.CONTRACT_VERSION`)

Evidence Management (Steny) is authoritative for cases, evidence identity, hashes, source references and extraction records. Retrieval (Varsha) owns chunks and retrieval metadata, keyed by the authoritative evidence and extraction IDs. Forensic Intelligence (Shebha) consumes validated chunk envelopes and does not write original evidence records. The frontend uses the FastAPI routes below.

## Offset and provenance rules

- `source_reference` identifies the submitted relative filename or controlled source reference. `stored_path` is the application-managed location needed for integrity verification; do not treat it as acquisition provenance.
- `sha256` is the lowercase SHA-256 digest of the stored evidence bytes. No original acquisition timestamp is inferred from a copied file's filesystem timestamps.
- `extracted_text` is derived parser output. Legacy `evidence.extracted_content` remains as a read-compatibility projection; the authoritative new record is in `extractions`.
- Chunk `char_offset_start` is inclusive and `char_offset_end` is exclusive. Both count Unicode code points in `extractions.extracted_text` (Python string indexing), not UTF-8 bytes or source-file offsets. A valid chunk must equal `extracted_text[start:end]` exactly.
- Page/message references are one-based where supplied. Null means the parser did not provide that location.
- Normalized text, transliterations, embeddings, summaries and other analysis remain derived data and must reference evidence IDs; vectors do not belong in `evidence`.

The JSON envelope is `EvidenceChunkContract` in `backend/schemas/contracts.py`. It nests an `EvidenceRecord`, `ExtractionRecord` and `ChunkRecord`, rejects extra fields, validates SHA-256 and verifies all IDs and offsets. Schema changes require incrementing the contract version and adding compatibility tests.

## SQLite ownership and migration

`evidence_registry.initialize_database()` uses additive DDL inside SQLite's transaction. It keeps the existing `evidence` and `audit_logs` tables and adds `cases`, `extractions`, `chunks`, `retrieval_indexes` and `schema_migrations`. Existing evidence and audit rows are not deleted or rebuilt. Existing extracted text is copied to `extractions` once with deterministic legacy extraction IDs. The legacy text column remains for current UI compatibility.

Before upgrading an existing deployment:

1. Stop the backend and confirm no process has the database open.
2. Copy `data/forensiq.db` to a separately secured location outside the application data directory. For example, in PowerShell: `Copy-Item -LiteralPath data/forensiq.db -Destination <secured-backup-path>`.
3. Keep the backup protected to the same standard as the case database; it contains evidence metadata and extracted text.
4. Start the new backend so the migration runs. The additive DDL and migration marker are committed in a SQLite transaction.
5. Check the database with `python -c "import sqlite3; c=sqlite3.connect('data/forensiq.db'); print(c.execute('PRAGMA integrity_check').fetchone()[0]); c.close()"` and exercise the case/evidence APIs.

If startup or the integrity check fails, stop the backend, preserve the failed database for diagnosis, and restore the pre-migration backup to `data/forensiq.db` before starting the old application version. A process interruption during the transaction should roll back, but recovery still starts from the backup. Migration tests use temporary databases with synthetic records only. Original evidence files are not migration inputs and are never changed by migration.

## APIs

All routes use JSON. Validation failures use 422, missing records use 404, and unconfigured folder scans use 403. Existing `/api/evidence`, `/api/evidence/{id}`, `/api/upload`, `/api/upload-folder`, `/api/history`, and `/api/evidence/{id}/verify` remain for existing clients. The legacy evidence-list/detail routes retain their old response fields for compatibility; use the contract routes for new integrations.

| Method and path | Purpose |
|---|---|
| `POST /api/cases` | Create case: `{ "case_name": "...", "case_description": "", "case_status": "open" }` |
| `GET /api/cases` | List cases |
| `GET /api/cases/{case_id}/evidence` | Contract evidence records for a case |
| `GET /api/evidence/{evidence_id}/extractions` | Extraction records, including parser metadata |
| `GET /api/evidence/{evidence_id}/chunks` | Chunks with code-point offset convention |
| `GET /api/evidence/{evidence_id}/provenance` | Evidence contract (including explicit `case_id: null` when unassigned) and validated extraction/chunk envelopes |
| `POST /api/search/rebuild` | Create missing chunks from extraction records and rebuild Unicode61 BM25 plus FTS5 trigram indexes |
| `POST /api/search/rebuild-vectors` | Build an optional local FAISS index (`bge-m3` default); returns 503 when dependencies or model files are unavailable |
| `POST /api/search` | Search with `{ "query": "...", "limit": 10, "ranking": "rrf" }`; experimental weighted mode requires explicit non-negative branch weights |

Upload form fields accept optional `case_id`. Folder scanning is disabled unless `FORENSIQ_SCAN_ROOTS` contains one or more authorized root directories separated by the platform path separator. Resolved scan targets must remain within one of those roots.

## Limits and duplicate policy

Defaults can be set with `FORENSIQ_MAX_UPLOAD_BYTES` (512 MiB), `FORENSIQ_MAX_FOLDER_BYTES` (2 GiB), and `FORENSIQ_MAX_FOLDER_FILES` (1000). A matching SHA-256 identifies duplicate content. Upload/folder ingestion report the existing record and retain the newly received copy as an unregistered duplicate, matching the prior single-upload behavior. Folder scanning reports duplicate content without creating another evidence record.

Application-managed successful upload copies are marked read-only after registration. This is an application/filesystem safeguard, not write-once media: a privileged user can change permissions. Folder scanning reads its authorized source in place and does not alter its permissions.

## Retrieval scope and automatic indexing addendum

Search requests use one scope convention across lexical, exact identifier, transliteration fallback and dense retrieval:

- `{"case_id":"<id>"}` searches only that case.
- Omitted `case_id` searches legacy evidence whose `evidence.case_id IS NULL`; the response identifies this as `legacy_unassigned`.
- `{"all_cases":true}` opts into cross-case search and the response identifies `all_cases`.
- Supplying both `case_id` and `all_cases: true` is invalid. Unknown case IDs return 404.

Every returned chunk includes its case ID. Frontend scope selection is also used when uploading evidence: selecting a case assigns new uploads to it; legacy and cross-case selections leave new uploads unassigned. Cross-case is an explicit retrieval choice, not the default.

After registration, ingestion creates stable chunks and rebuilds lexical derived indexes. It attempts to rebuild the local dense index and reports availability in `retrieval_indexing`; unavailable dense inference does not undo evidence registration. Rebuilds replace vector mappings from current chunks, and searches reject stale fingerprints. IndexFlatIP case filtering checks candidates before truncating to the requested limit.

No evidence rows or original files were reset or reassigned during this repair. The application does not provide a test-corpus reset endpoint; an operator must not use manual database deletion as a substitute for a reviewed, case-scoped reset procedure.

## Deletion contract

Folder membership is recorded in `evidence_folders` plus `evidence.folder_id` and `relative_path`. The deletion APIs are `POST /api/folders/{folder_id}/delete`, `POST /api/evidence/{evidence_id}/delete`, and `POST /api/evidence/clear`; each requires its documented exact confirmation phrase. Deletion audit events remain in the same SQLite `audit_logs` table with evidence IDs and hashes in event details. Source files are preserved. Relational and FTS cleanup is transactional; dense rebuild failures return 503 and leave model state `needs_repair`, which blocks dense results until a successful rebuild. See [DELETION_AND_RECOVERY.md](DELETION_AND_RECOVERY.md) for confirmation phrases and repair steps.

