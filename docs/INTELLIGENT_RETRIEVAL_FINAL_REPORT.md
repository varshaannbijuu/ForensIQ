# Intelligent retrieval implementation report

**Verdict: partial Phase 8 completion.** BGE-M3 now has complete pinned local weights, actual local CPU inference and a model-backed FAISS semantic retrieval/provenance integration test. A small synthetic BGE/lexical benchmark and a development-tuned RRF/weighted comparison were run. E5, actual IndicXlit, complete D/E ablations, browser workflow and network-blocked offline acceptance remain unavailable.

## A. Executive summary

The project has working provenance-linked lexical search and actual BGE-M3 semantic search through FAISS IndexFlatIP. Both deterministic FAISS safety tests and real BGE-generated embedding integration passed. E5 transfer did not complete; IndicXlit/Fairseq are absent. The 12-chunk benchmark is synthetic and only A/B/C plus weighted BM25/BGE were measured. No complete five-way or real-corpus claim is made.

## B. Final architecture

Evidence and extraction records remain in the Phase 2 SQLite database. Search-index rebuild creates stable chunks from extractions when none exist, stores normalized text as retrieval-derived data, and fills BM25/trigram FTS5 tables. Search classifies the query, runs the original lexical/trigram branches, performs exact identifier lookup, optionally adds IndicXlit candidate BM25 and edit-distance fallback, and optionally requests local dense results. RRF is the default fusion method. Results include chunk/evidence IDs, filename, source hash, source reference, page/message values, offsets, branch ranks and final rank/score.

## C. Technology implementation table

| Technology | Purpose | Repository status | Version/configuration |
|---|---|---|---|
| Unicode normalization | Search-only NFC, punctuation boundary handling, whitespace folding and casefold | Implemented and unit-tested | `unicode-nfc-casefold-v1` |
| SQLite FTS5 BM25 | Exact lexical branch | Implemented and tested on synthetic English/Malayalam | SQLite 3.45.3, unicode61 with `remove_diacritics 0` and identifier token characters |
| FTS5 trigram | Substring/partial branch | Implemented and tested on synthetic English/Malayalam | SQLite trigram tokenizer; searches shorter than 3 normalized characters are skipped |
| AI4Bharat IndicXlit | Candidate generation | Adapter implemented; package install/inference unavailable | `XlitEngine("ml")`, beam width 8, up to 5 candidates; scores unavailable from the documented API |
| CTranslate2 | Optional transliteration runtime | System Python 4.6.3 present; not used | IndicXlit's documented artifacts are Fairseq checkpoints and no supported conversion path was established. No conversion was attempted. [IndicXlit model docs](https://github.com/AI4Bharat/IndicXlit/blob/master/README.md) |
| Edit distance | Manglish fallback | Implemented and unit-tested | Levenshtein; bounded over at most 10,000 indexed chunks |
| BAAI/bge-m3 | Primary dense embeddings | Provisioned, loaded and inference tested | Revision `5617a9f61b028005a4858fdac845db406aefb181`; 2,271,145,830-byte weight SHA-256 verified against public manifest; project `.venv`, Torch 2.16.0+cpu |
| multilingual-e5-large | Alternative dense embeddings | Snapshot attempted; weight incomplete; inference skipped | Pinned revision `3d7cfbdacd47fdda877c5cd8a79fbcc4f2a574f3`; 2,239,611,368-byte weight transfer remained zero-byte incomplete |
| FAISS IndexFlatIP | Exact cosine-style vector retrieval | Deterministic and real BGE persistence/search/mapping tests passed | Metadata has config, vector count, index hash, chunk fingerprint and stable mapping version; corruption and stale chunks are rejected |
| Rule classifier | Four query classes | Implemented and unit-tested | IDENTIFIER, MANGLISH_CODEMIXED, NATIVE_MALAYALAM, ENGLISH_CONCEPTUAL |
| Identifier regex/boost | Exact identifiers | Implemented and tested with a case ID | Email, phone, SHA-256, dates and case-style identifiers; exact hit receives deterministic priority |
| RRF | Default hybrid rank fusion | Implemented | `k=60` |
| Weighted fusion | Experimental alternative | Implemented, unit-tested with explicit weights; not tuned/evaluated | Per-branch min/max score normalization; caller must supply weights |

## D. Query processing

English queries use original BM25, trigram and dense retrieval when available. Malayalam-script queries use Unicode-aware lexical/trigram and optional dense retrieval. Manglish/code-mixed queries additionally request IndicXlit candidates and candidate-specific BM25; if IndicXlit is absent, bounded edit-distance matching is used over Latin words in indexed chunks. Exact identifiers are detected before transliteration and searched as literal substrings. Classification is explainable and returned with its reason.

## E. Retrieval algorithms

BM25 and trigram rankings are separate. The original query remains a branch when transliteration is attempted. IndicXlit candidate scores are `null` because the checked `translit_word` interface returns candidate strings, not scores. Dense retrieval uses normalized vectors and IndexFlatIP if dependencies and files are present. RRF combines available ranked lists; exact identifier matches are deterministically promoted. Weighted fusion is experimental and has not been selected based on benchmark evidence.

## F. Provenance and evidence integrity

Search results join chunk records to the authoritative evidence row. They carry `evidence_id`, `chunk_id`, `file_sha256`, filename, source reference, extracted chunk text, page/message references and code-point offsets. Offsets are inclusive-start/exclusive-end indexes into the extraction string. Normalized text is derived separately; original evidence is not modified by indexing. Index rebuilding is explicit via `POST /api/search/rebuild`.

## G. Offline architecture

Lexical indexing and search use local SQLite only. Semantic loaders require local model directories and set `HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1`; they now reject model directories without recognized weight files before initialization. BGE local inference was run with those flags. No OS-level outbound block or application network monitor was run, so full offline acceptance is not verified. BGE's complete checkpoint is provisioned and its digest matches the public manifest. E5's resumable weight transfer remained incomplete; a 1 MiB range returned HTTP 206 at about 0.24 MB/s. Project `.venv` includes FlagEmbedding 1.4.2, sentence-transformers 6.3.0, Transformers 5.27.1 and CPU Torch 2.16.0; system Python has a separate stack. CTranslate2 4.6.3 is system-only. IndicXlit and Fairseq are absent.

## H. Testing report

| Category | Result | Findings |
|---|---|---|
| Existing Phase 2 and lexical suite | Included in latest full regression | HTTP, evidence contract, FTS and fallback cases remain in the suite |
| Actual BGE model inference | Passed | Real CPU inference for synthetic English, Malayalam and Manglish samples |
| Actual BGE + FAISS integration | Passed | Actual vectors, index persistence/reload, semantic query, stable chunk IDs and evidence provenance |
| FAISS index safety | Passed | Deterministic save/load mapping, corruption digest rejection and stale-chunk rejection |
| E5 inference | Skipped with explicit missing/incomplete weight reason | The resumable transfer did not complete |
| IndicXlit inference | Unavailable | Package/Fairseq installation failed; no real candidate test ran |
| Frontend lint/build | Passed | Browser workflow is still blocked; see Section M |
| Offline isolation | Partial | Model inference ran with Hub/Transformers offline flags; no outbound-denial monitor was used |

Latest full-suite command and result are recorded in `docs/PHASE_8_COMPLETION_REPORT.md` and `PROJECT_STATUS.md`. Use `$env:KMP_DUPLICATE_LIB_OK='TRUE'; .venv\Scripts\python.exe -m pytest -s -q`; without `-s`, pytest capture previously hit a FAISS native Windows fatal exception `0xc0000008`. Compilation, lint, build and `git diff --check` were run as recorded in the status file.

## I. Retrieval benchmark results

`docs/retrieval_dataset_v1.json` contains 12 synthetic chunks and disjoint 6-query development/test sets. Actual BGE and FTS5 results, per-query latency, index time, RSS and dev-only weighted-fusion selection are in `docs/RETRIEVAL_EVALUATION.md`. Test-set macro values for the measured configurations were:

| Configuration | Recall@5 | Recall@10 | MRR | nDCG@10 | Identifier Recall@1 |
|---|---:|---:|---:|---:|---:|
| A. BM25 | 0.8333 | 0.8333 | 0.8750 | 0.7628 | 0.1667 |
| B. BGE-M3 dense | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0.1667 |
| C. BM25 + BGE-M3 + RRF | 1.0000 | 1.0000 | 0.9167 | 0.9117 | 0.1667 |
| D. C + IndicXlit | Unavailable: actual IndicXlit absent |
| E. Full system | Unavailable as a complete configuration |

These are only a small synthetic smoke benchmark. RRF versus weighted BM25/BGE was compared without test leakage: weights `(0.4 BM25, 0.6 BGE)` were selected from development queries, then frozen. On the six test queries weighted fusion scored MRR 1.0000/nDCG@10 1.0000; RRF scored 0.9167/0.9117. This result does not generalize beyond the fixture. Transliteration Top-1/Top-5 are null, not zero, because actual IndicXlit was unavailable.

## J. Model comparison

Only BGE-M3 has complete weights and actual inference. Its CPU latency, indexing time and RSS observations are recorded in `docs/SEMANTIC_MODEL_PROVISIONING.md` and `docs/RETRIEVAL_EVALUATION.md`. E5 weights did not complete transfer, so model comparison was not performed.

## K. Ranking comparison

RRF and weighted fusion are implemented. The synthetic evaluation selected weighted BM25/BGE weights on development queries only and compared once on the held-out test split. RRF remains the configured default; the six-query fixture is insufficient to select production fusion.

## L. Security review

FTS query terms are quoted and passed as SQL parameters; query length and result limits are bounded. Exact identifiers are not transliterated. FAISS index digest mismatch, stale source chunks and inconsistent mapping are refused with rebuild errors. CPU inference resource use remains material (observed RSS near 1.86 GB after inference); no network firewall validation or representative adversarial-query test was run. No complete security audit is claimed.

## M. Frontend integration

The Search tab submits query text to `/api/search`, offers explicit lexical index rebuild, displays class/branch status and renders ranked chunks with hash and offsets. Its API base can now be selected using `VITE_API_URL`, and allowed browser origins through `FORENSIQ_CORS_ORIGINS`. ESLint and production Vite build pass. Browser behavior remains unverified: a temporary synthetic API process did not become reachable on a free port, and the existing listener on port 8000 was not used.

## N. Bugs and limitations

- BGE-M3 semantic inference is operational on CPU; E5 is not provisioned and IndicXlit is unavailable.
- The synthetic benchmark measures A/B/C and weighted BM25/BGE only; D and complete E remain unavailable.
- Candidate confidences are unavailable through the selected IndicXlit wrapper.
- FTS behavior was tested on a small synthetic corpus only.
- Fuzzy fallback is bounded and can miss chunks after its 10,000-row scan cap.
- Weighted fusion remains caller-configurable in the application. The one benchmark grid search is isolated in its runner and tunes on development only.
- Browser interaction and network-denied offline operation remain unverified.

## O. Reproducibility

Environment observed: Windows, Python 3.12.4, SQLite 3.45.3 with FTS5/trigram. Project `.venv` uses Torch 2.16.0+cpu, FlagEmbedding 1.4.2, sentence-transformers 6.3.0, Transformers 5.27.1 and faiss-cpu 1.16.1. BGE model revision/digest and CPU timings are recorded in the provisioning report. Synthetic fixture runs use isolated temporary databases; the application database was not used by benchmark tests. The core package pins are in `requirements-retrieval.txt`; IndicXlit's separate install failed in Fairseq metadata as documented. Re-run commands are in `docs/PHASE_8_COMPLETION_REPORT.md`.

## P. Final acceptance checklist

| Requirement | Status |
|---|---|
| Unicode multilingual normalization | PASS WITH LIMITATIONS |
| FTS5 BM25 and trigram | PASS WITH LIMITATIONS |
| Actual IndicXlit multi-candidate inference | NOT TESTED; dependency/Fairseq install unavailable |
| CTranslate2 compatibility proof | NOT ESTABLISHED; no supported conversion path found, no conversion forced |
| BGE-M3 local embeddings | PASS; real local CPU inference |
| E5 alternative model | NOT TESTED; weight transfer incomplete |
| FAISS IndexFlatIP persistence/search | PASS WITH LIMITATIONS; deterministic safety tests plus actual BGE vectors |
| Query classifier and identifier protection | PASS WITH LIMITATIONS |
| RRF and experimental weighted fusion | PASS WITH LIMITATIONS |
| Result provenance contract | PASS WITH LIMITATIONS |
| Search API | PASS WITH LIMITATIONS |
| Frontend lint/build | PASS WITH LIMITATIONS; browser not tested |
| Offline operation with all models | NOT TESTED |
| Five-way benchmark and model/ranking comparison | PARTIAL; A/B/C and weighted BM25/BGE measured; D/E and E5 unavailable |
| Complete intelligent retrieval module | FAIL (mandatory model-backed features and evaluation missing) |

## Q. Final verdict

The system now supports a local BGE-M3 semantic path and passed a real BGE/FAISS/provenance integration test. It is **not ready for full Phase 8 acceptance**: E5 weights, real IndicXlit inference, complete D/E evaluation, browser workflow and network-denied offline verification remain open. The synthetic benchmark does not establish general forensic retrieval quality.

## Addendum: case isolation and ingestion lifecycle repair

Current search applies one explicit scope through BM25, trigram, exact identifiers, Manglish fuzzy fallback, and dense retrieval:

| Request scope | Behavior |
|---|---|
| `case_id` | Search that case only; unknown ID returns 404 |
| neither field | Search unassigned legacy evidence only |
| `all_cases: true` | Explicit cross-case search |

Results include each chunk's `case_id` and a response scope label. The frontend exposes these scopes; choosing a case also assigns later uploads to that case. Dense filtering is applied before the requested result limit.

Ingestion now creates chunks and rebuilds lexical indexes automatically. It attempts a dense rebuild and reports model/index state; missing local inference does not undo evidence registration. Rebuilds replace vector mappings, and search refuses stale chunk fingerprints. Dense rebuild still recomputes the full corpus synchronously and can make uploads slow with BGE-M3.

Read-only inspection found 28 evidence rows in the active database, zero case rows, all 28 unassigned, and 13 filenames containing “Authcor.” This supports unassigned legacy evidence as the source of cross-case appearance; no Authcor case record was present. No evidence was deleted, modified, or reassigned. There is no case-scoped test-corpus reset endpoint, so no reset was attempted.

### Current verification for this addendum

- `tests/test_data_contract.py`: 9 passed; includes real HTTP isolation with same-name and overlapping text in cases A/B and an unassigned legacy record.
- `tests/test_retrieval_lexical.py`: 9 passed.
- Individual FAISS persistence/mapping, actual BGE embedding/search/provenance, and stale-index tests passed. E5 inference remains unavailable because E5 weights are incomplete.
- Full current regression command: `$env:KMP_DUPLICATE_LIB_OK='TRUE'; $env:HF_HUB_OFFLINE='1'; $env:TRANSFORMERS_OFFLINE='1'; .venv\Scripts\python.exe -m pytest -s -q` — **23 passed, 1 skipped, 2 FastAPI deprecation warnings**, 66.46 seconds. This includes dense case-filter top-1 coverage. The skipped test is multilingual-e5-large inference because its weights are incomplete. Runs without the documented FAISS workaround have hit Windows `_swigfaiss` DLL initialization failure.
- Python compilation, frontend lint/build, and `git diff --check` passed. Browser search workflow was not run.

Automatic chunks remain paragraph/character-window based. Parser-provided page/message structure is not reliable across every supported format. No test reset procedure is implemented. Filesystem read-only permissions do not provide complete immutability.
