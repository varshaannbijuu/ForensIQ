# ForensIQ project status

## Phase 1 — Audit

**PASS WITH LIMITATIONS.** Existing FastAPI/SQLite evidence-management prototype and React/Vite frontend were inspected. No automated tests existed at the start. Frontend lint/build were unavailable because frontend packages are not installed in the project environment.

## Phase 2 — Shared data contract and provenance

**PASS WITH LIMITATIONS.** Added additive SQLite schema migration, case APIs, extraction/chunk/retrieval metadata tables, shared Pydantic contract version 1.0, provenance APIs, migration docs and tests. Real HTTP tests use Uvicorn plus standard-library urllib because installed Starlette 1.10.0 has no compatible installed httpx client. Existing records without case IDs remain explicitly unassigned. Read-only permissions do not provide write-once immutability.

## Phase 3 — Secure evidence ingestion

**NOT STARTED.** Phase 3 work was interrupted before implementation. Existing partial upload limits, scan-root allowlisting, path traversal checks, duplicate behavior and read-only permissions were added during Phase 2 work, but full Phase 3 requirements have not been met or validated.

## Intelligent retrieval — current implementation

**PASS WITH LIMITATIONS (lexical prototype); overall retrieval module is incomplete.**

- Added Unicode NFC/casefold derived normalization, stable chunking from extraction records, SQLite FTS5 unicode61 BM25, a separate FTS5 trigram index, and index rebuild support.
- Added rule-based query classes, regex identifier detection, SQL exact identifier lookup and deterministic boost, RRF, and experimental min/max normalized weighted score fusion requiring caller-provided weights.
- Added optional local BGE-M3 / multilingual-e5-large adapters, exact FAISS IndexFlatIP build and stable SQLite vector mappings. Actual model indexing/search is unavailable in this environment.
- Added an IndicXlit adapter, multiple candidate representation handling, identifier shielding and character edit-distance fallback. Actual IndicXlit inference is unavailable in this environment; candidate confidence remains null because the documented `XlitEngine.translit_word` output provides candidate strings without scores.
- Connected the Search tab to lexical/hybrid endpoints with index rebuild, ranked provenance and branch availability messaging.

### Environment and verification

- Python 3.12.4; SQLite 3.45.3 with FTS5 and trigram support.
- Current virtualenv does not include FAISS, FlagEmbedding, Sentence Transformers, Transformers, Torch, CTranslate2 or `ai4bharat.transliteration`. No model directories were found in the project.
- Most recent `python -m compileall -q backend tests`: passed.
- Most recent `python -m pytest -q`: **17 passed**, 2 existing FastAPI `on_event` deprecation warnings.
- `npm run lint`: passed. `npm run build`: passed. Browser behavior was not manually exercised.
- Tests cover normalization, Malayalam/Latin BM25, trigram, generated chunks, query classification, identifier boost, explicit weighted fusion, synthetic IndicXlit adapter output, edit-distance fallback, real HTTP lexical search and prior Phase 2 contracts.
- Actual BGE-M3/E5 inference, FAISS persistence/search, IndicXlit inference, CTranslate2 conversion, outbound-network blocking, retrieval benchmark and frontend lint/build are not verified.

### Known limitations and risks

- No local model weights or retrieval dependencies were acquired. Semantic retrieval returns an explicit unavailable status; Manglish uses edit-distance fallback when IndicXlit is absent.
- No five-way ablation dataset/results or measured model/ranking comparison exists. Do not describe prototype retrieval as complete or claim performance gains.
- FTS5 tokenization is tested against small synthetic Malayalam/English fixtures, not a representative corpus.
- Weighted fusion is implemented but not tuned on development data; RRF is the default.
- The frontend source was updated and lint/build pass; browser behavior remains unverified.
- Model loading sets Hugging Face offline environment variables, but OS-level outbound network blocking was not tested.
- Existing project has sample and incoming files under ignored `data/`; automated tests use synthetic temporary fixtures and do not index the existing application DB.

## Next work before retrieval completion

Install and locally provision the agreed optional dependencies and models, verify IndicXlit inference and CTranslate2 compatibility evidence, run model-backed tests, construct separated development/test relevance judgments, complete ablations, and verify frontend build/workflows. Keep Phase 3 evidence hardening as a distinct unfinished phase.
