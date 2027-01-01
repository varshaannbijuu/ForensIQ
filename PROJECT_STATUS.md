# ForensIQ project status

## Phase 1 — Repository audit

**PASS WITH LIMITATIONS.** Existing FastAPI/SQLite and React/Vite evidence intake prototype audited. No tests existed. Python syntax and API import passed. Frontend lint/build could not run because the local frontend executables were unavailable.

## Phase 2 — Data model, contract and provenance

**PASS WITH LIMITATIONS.** Added an additive SQLite migration, case CRUD/list API, extraction and chunk tables, a versioned shared Pydantic contract and provenance APIs. Existing evidence/audit rows are preserved, and legacy extracted text is copied into the extraction table. Chunks are validated against exact extracted-text slices using Unicode code-point offsets. A focused final verification added real HTTP tests and integrity checks; Phase 3 has not started.

### Validation

- Python `compileall`: passed.
- Installed versions inspected: FastAPI 0.168.0, Starlette 1.10.0; neither `httpx` nor `httpx2` is installed. No dependency was added or changed.
- `pytest -q`: 7 passed.
- Tests cover legacy migration and preservation, restart/idempotence, foreign keys, case/evidence/extraction/chunk relationships, contract validation, upload limits, read-only mode, duplicate handling, scan allowlisting, traversal rejection and persistence.
- Real HTTP integration tests launch the app with Uvicorn on loopback and use standard-library `urllib`; they cover case creation, evidence upload/listing, extraction retrieval, chunk retrieval, provenance serialization, legacy unassigned records and hash verification after external modification.
- Python `compileall`: passed. `git diff --check`: passed.

### Limitations

- Legacy evidence rows can remain unassigned to a case (`case_id = null`) to avoid fabricating case membership.
- `evidence.extracted_content` remains duplicated as a compatibility projection until frontend consumers move to the extraction API.
- Read-only permissions are a best-effort application safeguard, not write-once storage or complete immutability. The HTTP test confirms normal write-open is denied on this Windows environment and that hash verification reports external modification after permissions are changed.
- Default upload size, folder size and count limits are implemented. Folder scanning is disabled until an operator configures `FORENSIQ_SCAN_ROOTS`.
- Frontend build remains unverified in this environment because frontend dependencies are unavailable.
- Migration backup is documented with backup, integrity-check and restore steps; automatic pre-migration backup is not implemented.

## Next phase

Phase 3 can proceed after review: evidence ingestion hardening and shared provenance integration. Retrieval indexing remains unimplemented.

