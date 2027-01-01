# Intelligent retrieval implementation report

**Verdict: incomplete; not ready to claim as a complete intelligent retrieval module.** This report records what is implemented in the repository and what was actually exercised in the available environment. The requested embedding models, vector runtime, IndicXlit runtime, representative benchmark and frontend build are unavailable here.

## A. Executive summary

The project now has working local lexical search over provenance-linked chunks. It includes Unicode normalization, SQLite FTS5 BM25, an FTS5 trigram branch, query classification, exact identifier retrieval, RRF, experimental weighted fusion, a hybrid search API and a React Search interface wired to that API. Semantic and IndicXlit adapters exist in code but cannot run without optional packages and local model files. They return explicit unavailable states; no remote service or substitute model is used.

## B. Final architecture

Evidence and extraction records remain in the Phase 2 SQLite database. Search-index rebuild creates stable chunks from extractions when none exist, stores normalized text as retrieval-derived data, and fills BM25/trigram FTS5 tables. Search classifies the query, runs the original lexical/trigram branches, performs exact identifier lookup, optionally adds IndicXlit candidate BM25 and edit-distance fallback, and optionally requests local dense results. RRF is the default fusion method. Results include chunk/evidence IDs, filename, source hash, source reference, page/message values, offsets, branch ranks and final rank/score.

## C. Technology implementation table

| Technology | Purpose | Repository status | Version/configuration |
|---|---|---|---|
| Unicode normalization | Search-only NFC, punctuation boundary handling, whitespace folding and casefold | Implemented and unit-tested | `unicode-nfc-casefold-v1` |
| SQLite FTS5 BM25 | Exact lexical branch | Implemented and tested on synthetic English/Malayalam | SQLite 3.45.3, unicode61 with `remove_diacritics 0` and identifier token characters |
| FTS5 trigram | Substring/partial branch | Implemented and tested on synthetic English/Malayalam | SQLite trigram tokenizer; searches shorter than 3 normalized characters are skipped |
| AI4Bharat IndicXlit | Candidate generation | Adapter implemented; real inference unavailable | `XlitEngine("ml")`, beam width 8, up to 5 candidates; scores unavailable from the documented API |
| CTranslate2 | Optional transliteration runtime | Not used; compatibility unverified | Upstream documents Fairseq checkpoint `.pt` and Fairseq generation; no supported CTranslate2 conversion was found in the checked docs. [IndicXlit model docs](https://github.com/AI4Bharat/IndicXlit/blob/master/README.md) |
| Edit distance | Manglish fallback | Implemented and unit-tested | Levenshtein; bounded over at most 10,000 indexed chunks |
| BAAI/bge-m3 | Primary dense embeddings | Local adapter implemented; not executable here | Requires FlagEmbedding, FAISS, local model directory |
| multilingual-e5-large | Alternative dense embeddings | Local adapter implemented; not executable here | Uses `query:` and `passage:` prefixes; requires sentence-transformers, FAISS, local model directory |
| FAISS IndexFlatIP | Exact cosine-style vector retrieval | Adapter implemented; not executable here | L2-normalizes vectors, records chunk position mapping in SQLite |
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

Lexical indexing and search use local SQLite only. Semantic loaders require local model directories and set `HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1`; no normal query path downloads a model. This is not an air-gap claim. OS-level outbound blocking was not performed. The current environment has no model weights, FAISS, FlagEmbedding, Sentence Transformers, Transformers, Torch, CTranslate2 or IndicXlit package, so dense/transliteration offline execution is not verified.

## H. Testing report

| Category | Tests | Passed | Failed | Skipped | Findings |
|---|---:|---:|---:|---:|---|
| Phase 2 data/API/integrity | 8 | 8 | 0 | 0 | Real HTTP tests use loopback Uvicorn + `urllib`; legacy null-case and external-modification detection covered |
| Retrieval normalization/lexical/hybrid/evaluation helpers | 9 | 9 | 0 | 0 | Synthetic Malay/English, FTS/trigram, identifiers, candidate adapter contract and fallback covered |
| Dense model/FAISS integration | 0 | 0 | 0 | 1 | Not run: dependencies and model files absent; tested explicit unavailable error only |
| Real IndicXlit inference | 0 | 0 | 0 | 1 | Not run: package/model absent; adapter behavior tested with a fake engine |
| Frontend lint/build | 0 | 0 | 0 | 0 | `npm run lint` and `npm run build` passed; browser behavior was not manually exercised |
| Offline network isolation | 0 | 0 | 0 | 1 | Not run at OS/container firewall level |

Executed: `.venv\Scripts\python.exe -m compileall -q backend tests` (passed), `.venv\Scripts\python.exe -m pytest -q` (17 passed, 2 existing FastAPI startup deprecation warnings), `npm run lint` (passed), `npm run build` (passed), and `git diff --check` (passed). No benchmark command or model-backed test was run.

## I. Retrieval benchmark results

No relevance-judged development/test dataset or five-way ablation has been run. Recall@5, Recall@10, MRR, nDCG@10, exact identifier Recall@1, transliteration Top-1/Top-5, latency, indexing time and memory measurements are **not available**. The repository includes metric helpers only; no retrieval improvement is claimed.

| Configuration | Status |
|---|---|
| A. BM25 only | Implemented; no benchmark measurement |
| B. Dense only | Adapter exists; runtime unavailable; no measurement |
| C. BM25 + dense + RRF | Orchestrator exists; dense unavailable; no measurement |
| D. C + transliteration | Adapter exists; runtime unavailable; no measurement |
| E. Full classification/identifier/fusion | Prototype implemented; no held-out evaluation |

## J. Model comparison

No BGE-M3 or multilingual-e5-large model was available. Accuracy, latency, memory and indexing-time comparison was not performed.

## K. Ranking comparison

RRF and weighted fusion are implemented, but no development-set tuning or test-set comparison was performed. RRF remains the configured default without a claim that it is empirically superior for this corpus.

## L. Security review

FTS query terms are quoted and passed as SQL parameters; query length and result limits are bounded. Exact identifiers are not transliterated. Retrieved evidence is treated as text. Remaining risks include unbounded model resource use, untested corrupt FAISS handling, no network firewall validation, and no representative adversarial-query test. No complete security audit is claimed.

## M. Frontend integration

The Search tab submits query text to `/api/search`, offers explicit lexical index rebuild, displays class/branch status and renders ranked chunks with hash and offsets. The user can navigate to evidence already loaded in the explorer. ESLint and production Vite build pass; browser behavior was not manually exercised.

## N. Bugs and limitations

- Semantic and real transliteration branches cannot run in this environment.
- There is no representative code-mixed benchmark or measured five-way ablation.
- Candidate confidences are unavailable through the selected IndicXlit wrapper.
- FTS behavior was tested on a small synthetic corpus only.
- Fuzzy fallback is bounded and can miss chunks after its 10,000-row scan cap.
- Weighted fusion weights are caller-supplied and unvalidated against development/test leakage.
- Browser interaction and offline network isolation remain unverified.

## O. Reproducibility

Environment observed: Windows, Python 3.12.4, SQLite 3.45.3 with FTS5/trigram. Synthetic fixtures are generated in temporary databases by `tests/test_retrieval_lexical.py`; application data was not indexed for these tests. Run compilation and pytest as shown in Section H. For dense inference, install `requirements-retrieval.txt`, provision local model directories and set `FORENSIQ_BGE_M3_PATH`, `FORENSIQ_E5_LARGE_PATH`, `FORENSIQ_INDEX_DIR` and optionally `FORENSIQ_EMBEDDING_DEVICE`. Model revisions and hardware measurements have not been recorded because no models were loaded.

## P. Final acceptance checklist

| Requirement | Status |
|---|---|
| Unicode multilingual normalization | PASS WITH LIMITATIONS |
| FTS5 BM25 and trigram | PASS WITH LIMITATIONS |
| Actual IndicXlit multi-candidate inference | NOT TESTED |
| CTranslate2 compatibility proof | NOT TESTED; no supported conversion path established |
| BGE-M3 local embeddings | NOT TESTED |
| E5 alternative model | NOT TESTED |
| FAISS IndexFlatIP persistence/search | NOT TESTED |
| Query classifier and identifier protection | PASS WITH LIMITATIONS |
| RRF and experimental weighted fusion | PASS WITH LIMITATIONS |
| Result provenance contract | PASS WITH LIMITATIONS |
| Search API | PASS WITH LIMITATIONS |
| Frontend lint/build | PASS WITH LIMITATIONS |
| Offline operation with all models | NOT TESTED |
| Five-way benchmark and model/ranking comparison | FAIL (not performed) |
| Complete intelligent retrieval module | FAIL (mandatory model-backed features and evaluation missing) |

## Q. Final verdict

The lexical retrieval prototype is suitable for a local demonstration after building its FTS indexes. The complete Intelligent Knowledge Retrieval Module is **not ready for full integration acceptance or a demonstration claiming semantic and IndicXlit retrieval** until model dependencies/weights are provisioned, model-backed tests pass, frontend build is verified, and a separated relevance benchmark is run.
