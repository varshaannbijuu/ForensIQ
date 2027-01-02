# ForensIQ project status

## Phase 1 — Audit

**PASS WITH LIMITATIONS.** Existing FastAPI/SQLite evidence-management prototype and React/Vite frontend were inspected. No automated tests existed at the start. Frontend lint/build were unavailable because frontend packages are not installed in the project environment.

## Phase 2 — Shared data contract and provenance

**PASS WITH LIMITATIONS.** Added additive SQLite schema migration, case APIs, extraction/chunk/retrieval metadata tables, shared Pydantic contract version 1.0, provenance APIs, migration docs and tests. Real HTTP tests use Uvicorn plus standard-library urllib because installed Starlette 1.10.0 has no compatible installed httpx client. Existing records without case IDs remain explicitly unassigned. Read-only permissions do not provide write-once immutability.

## Phase 3 — Secure evidence ingestion

**NOT STARTED.** Phase 3 work was interrupted before implementation. Existing partial upload limits, scan-root allowlisting, path traversal checks, duplicate behavior and read-only permissions were added during Phase 2 work, but full Phase 3 requirements have not been met or validated.

## Phase 8 — Local AI retrieval

**PARTIAL. BGE-M3 semantic retrieval is operational locally; Phase 8 acceptance remains open.**

- Preserved the existing lexical path and passed its regression cases.
- BGE-M3 is provisioned at pinned revision `5617a9f61b028005a4858fdac845db406aefb181`. Its 2,271,145,830-byte checkpoint SHA-256 matches the public model manifest.
- Project `.venv` BGE stack is Python 3.12.4, Torch 2.16.0+cpu, FlagEmbedding 1.4.2, sentence-transformers 6.3.0, Transformers 5.27.1 and FAISS 1.16.1. Actual local CPU inference produced normalized 1,024-dimensional English, Malayalam and Manglish vectors.
- Added BGE-generated vector insertion, persistence/reload, semantic query and provenance tests. Added index metadata (IndexFlatIP, count, normalization, mapping version, corpus fingerprint and index SHA-256) and stale/corrupt index refusal.
- multilingual-e5-large is not provisioned. Its 2,239,611,368-byte weight was still zero-byte incomplete after a pinned resumable snapshot attempt; a 1 MiB range ran at ~0.24 MB/s.
- AI4Bharat IndicXlit/Fairseq remain unavailable after Fairseq metadata failure (`fairseq/version.txt` missing). CTranslate2 4.6.3 exists only in system Python; no supported conversion path was established or forced. WSL distro enumeration returned `Wsl/ E_ACCESSDENIED`.
- The synthetic dataset has 12 chunks with 6 development and 6 test queries. A/B/C BGE and lexical results plus development-tuned weighted comparison are in `docs/RETRIEVAL_EVALUATION.md`. D and complete E remain unavailable; no general performance claim is made.
- Actual BGE model loading and retrieval were run with Hugging Face/Transformers offline flags. OS/process network isolation was not tested.
- Frontend now supports `VITE_API_URL` and configurable `FORENSIQ_CORS_ORIGINS`, but the isolated API browser test did not become reachable on a free port. Browser workflow is unverified.

### Verification commands and results (prior Phase 8 run)

- Earlier full regression command: `$env:KMP_DUPLICATE_LIB_OK='TRUE'; $env:HF_HUB_OFFLINE='1'; $env:TRANSFORMERS_OFFLINE='1'; .venv\Scripts\python.exe -m pytest -s -q` — **22 passed, 1 skipped, 2 FastAPI `on_event` deprecation warnings**, 70.83 seconds. This predates the isolation changes below and is not the current full-suite result.
- Earlier model-focused test: **5 passed, 1 skipped**. E5 skipped due missing/incomplete weights.
- Benchmark: `.venv\Scripts\python.exe scripts\evaluate_retrieval_dataset.py` — actual BGE A/B/C and dev-only selected weighted fusion; results documented in `docs/RETRIEVAL_EVALUATION.md`.
- Compile: `.venv\Scripts\python.exe -m compileall -q backend tests scripts` passed; frontend `npm run lint` and `npm run build` passed; `git diff --check` passed; `.venv\Scripts\python.exe -m pip check` reports no broken requirements.
- Windows FAISS pytest requires `-s` and `KMP_DUPLICATE_LIB_OK=TRUE`; without capture workaround the earlier native exception was `0xc0000008`.

Detailed records: `docs/LOCAL_MODEL_ENVIRONMENT_DIAGNOSIS.md`, `docs/SEMANTIC_MODEL_PROVISIONING.md`, `docs/INDICXLIT_RUNTIME_SETUP.md`, `docs/SEMANTIC_RETRIEVAL_VERIFICATION.md`, `docs/TRANSLITERATION_VERIFICATION.md`, `docs/RETRIEVAL_EVALUATION.md` and `docs/PHASE_8_COMPLETION_REPORT.md`.

### Remaining acceptance blockers

Complete and verify E5, install and test actual IndicXlit, complete configurations D/E and transliteration metrics, run a browser workflow against an isolated test API, and perform controlled network-denied offline verification. Phase 3 evidence hardening remains separately unfinished.

## Evidence isolation and retrieval lifecycle repair (current)

**Implemented with limitations; no original evidence files or rows were reset.** Read-only inspection of `data/forensiq.db` found 28 evidence rows, zero cases, and all 28 with `case_id IS NULL`; 13 original filenames contain “Authcor.” The previous retrieval code searched all chunks without case filtering, allowing legacy records to appear in every search. “Authcor” was not a case record in this database.

- Lexical BM25/trigram, fuzzy Manglish fallback, exact identifier search, and dense retrieval now share scopes: one case, legacy unassigned (default), or explicitly requested all-cases. Results expose `case_id` and the chosen scope. The frontend has a scope picker and create-case control; selecting a case applies it to later uploads.
- Ingestion creates chunks and refreshes lexical indexes automatically. It attempts dense rebuild and reports unavailable status without rolling back evidence. Rebuilds replace vector mappings from current chunks; stale fingerprints are refused. Dense search filters the exact IndexFlatIP result set before limiting results.
- Added real HTTP regression coverage with two cases containing same-name and overlapping-content evidence plus legacy evidence.
- No reset/reassignment was performed. A test-corpus-only audited reset API is not implemented, so no destructive reset should be claimed.

Verification actually run for this repair:

- `.venv\Scripts\python.exe -m pytest tests\test_data_contract.py -q`: **9 passed**, 2 FastAPI deprecation warnings.
- `.venv\Scripts\python.exe -m pytest tests\test_retrieval_lexical.py -q`: **9 passed**.
- Individually: FAISS IndexFlatIP persistence/mapping **passed**; actual BGE embedding/search/provenance **passed** in 53.71 seconds; stale-index rejection **passed**. E5 remains unavailable/skipped as documented above.
- The current final full-suite result, including deletion work, is recorded in the deletion section below. The documented Windows FAISS workaround is required for reliable full-suite execution.
- Browser search workflow was not run.

Remaining limitations: dense rebuild recomputes the full vector index synchronously during ingestion and can add substantial upload latency with BGE-M3. Automatic chunks are character-offset-preserving paragraph windows; page/message-aware structural chunking remains parser-dependent. No test-corpus reset endpoint exists. Filesystem permissions are not write-once protection.

## Evidence deletion, folder deletion, and index cleanup (current)

**Implemented and verified with limits.** Schema migration 3 persists folder groups and removes the audit table's evidence foreign-key restriction while preserving existing audit rows. Folder uploads and authorized scans now retain group IDs and relative paths. Folder delete is whole-group only, including nested uploaded paths; the UI contains no per-file delete action in the folder listing. Standalone deletion is a separate selected-document action. Clear All requires a typed confirmation containing the evidence count and preserves cases, configuration, audit history, and source files.

Deletion records operation, affected IDs, hashes, case references, folder reference, timestamp, and an unauthenticated local actor label in SQLite audit history. One transaction removes evidence, extractions, chunks, FTS5/BM25 rows, normalized retrieval rows, retrieval metadata, and vector mappings. FAISS rebuilds from remaining chunks; empty indexes and metadata are removed. Dense index state blocks search if repair fails, and APIs return 503 rather than claiming full success. Source files are never unlinked.

Verification: full command `$env:KMP_DUPLICATE_LIB_OK='TRUE'; $env:HF_HUB_OFFLINE='1'; $env:TRANSFORMERS_OFFLINE='1'; .venv\Scripts\python.exe -m pytest -s -q` — **27 passed, 1 skipped, 2 FastAPI deprecation warnings**, 72.87 seconds. New deletion tests cover nested whole-folder removal, outside-folder survival, lexical/vector cleanup, audit persistence, clear-all isolation, cancellation, failed dense rebuild, and no per-file folder control. Existing E5 inference remains the skipped test. `.venv\Scripts\python.exe -m compileall -q backend tests scripts`, frontend `npm run lint`, frontend `npm run build`, and `git diff --check` all passed.

There is no account access control, legal hold, or retention policy in the existing application. Audit rows are in the same SQLite database and are not tamper-proof. On HTTP 503 after deletion, evidence records and the audit event have already committed; source files remain, dense search is blocked for the failed model, and the documented model rebuild is the recovery action. See `docs/DELETION_AND_RECOVERY.md`.
