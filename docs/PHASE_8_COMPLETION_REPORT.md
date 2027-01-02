# Phase 8 completion report

**Phase 8 is not fully complete.** BGE-M3 is provisioned, loaded locally and integrated with FAISS. E5 provisioning did not complete, actual IndicXlit inference is unavailable, the five configurations cannot all be evaluated, and browser/offline isolation acceptance is incomplete.

## Component status

| Status | Component | Evidence |
|---|---|---|
| Implemented | BGE-M3 adapter, E5 adapter, FAISS IndexFlatIP, stable mappings, RRF/weighted fusion, IndicXlit adapter | Existing implementation plus Phase 8 verification/fixes |
| Provisioned | BGE-M3 | Pinned revision `5617a9f61b028005a4858fdac845db406aefb181`, 2,271,145,830-byte weights, SHA-256 matches official manifest |
| Loaded | BGE-M3 | Local-only load in project `.venv`, CPU-only |
| Inference tested | BGE-M3 | Actual English/Malayalam/Manglish embeddings, 1,024 dims, finite and normalized; semantic similarity checks recorded in `SEMANTIC_MODEL_PROVISIONING.md` |
| Integrated | BGE-M3 + FAISS | Actual BGE vectors inserted, persisted/reloaded, searched and mapped to evidence provenance in the model-backed integration test |
| Verified | BGE/FAISS synthetic integration | Model-backed test and deterministic persistence/corruption/staleness tests pass |
| Provisioning attempted | multilingual-e5-large | Pinned snapshot fetched small files but 2,239,611,368-byte weight remained zero-byte incomplete; 1 MiB range measured about 0.24 MB/s. No E5 inference claim. |
| Not provisioned | AI4Bharat IndicXlit | Windows Python 3.12 Fairseq metadata build failed on missing `fairseq/version.txt`; WSL enumeration returned access denied |
| Not verified | CTranslate2 conversion | CTranslate2 4.6.3 is in system Python; no supported IndicXlit conversion established or forced |
| Measured | A BM25, B BGE dense, C BM25+BGE RRF | Six held-out synthetic test queries; values in `RETRIEVAL_EVALUATION.md` |
| Measured | Weighted fusion comparison | Weights selected on development split only (BM25 0.4/BGE 0.6), then applied to test split; fixture-only result in evaluation report |
| Unavailable | D with actual IndicXlit; E complete full system | Transliteration Top-1/Top-5 are null because actual IndicXlit did not initialize |
| Not verified | Browser workflow | Frontend env-configurable API origin and backend CORS origin were added; isolated API process did not become reachable on free port 8100, and no unrelated process/data was touched |
| Partial | Offline operation | Actual BGE local-only inference ran with Hub/Transformers offline flags. No OS/process network monitor or outbound-denial test was performed. |

## Commands used

```powershell
$env:KMP_DUPLICATE_LIB_OK = 'TRUE'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
.\.venv\Scripts\python.exe -m pytest -s -q
.\.venv\Scripts\python.exe -m compileall -q backend tests scripts
git diff --check
Push-Location frontend
npm run lint
npm run build
Pop-Location
```

Benchmark:

```powershell
$env:KMP_DUPLICATE_LIB_OK = 'TRUE'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
.\.venv\Scripts\python.exe scripts\evaluate_retrieval_dataset.py
```

## Regression outcome

Latest full-suite result: **22 passed, 1 skipped, 2 FastAPI deprecation warnings** in 70.83 seconds. The single skipped case is multilingual-e5-large actual inference because its pinned weight artifact remained incomplete. BGE's actual model-backed test passed. FAISS requires `-s` in pytest and `KMP_DUPLICATE_LIB_OK=TRUE` on this Windows environment.

After cleaning abandoned BGE download-cache partials (while retaining the full verified checkpoint), the focused model suite reran as **5 passed, 1 skipped**. The E5 skip remained explicit.

Compilation passed (`.venv\Scripts\python.exe -m compileall -q backend tests scripts`), `git diff --check` passed, `.venv\Scripts\python.exe -m pip check` reported no broken requirements, and frontend `npm run lint` and `npm run build` passed.

The 12-chunk dataset is synthetic and too small to support claims about real forensic workload performance. No E5 comparison or full transliteration-enabled five-way ablation is claimed.
