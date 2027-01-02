# Retrieval evaluation

## Dataset and split discipline

`docs/retrieval_dataset_v1.json` contains 12 synthetic chunks, 6 development queries and 6 test queries. It is deliberately not presented as a representative forensic corpus. Chunk labels are synthetic judgments. The benchmark script creates a temporary SQLite database and does not index the application database or incoming evidence.

The benchmark command was:

```powershell
$env:KMP_DUPLICATE_LIB_OK = 'TRUE'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
.\.venv\Scripts\python.exe scripts\evaluate_retrieval_dataset.py
```

The run used actual local BGE-M3 embeddings and FAISS for the dense configurations. BM25 uses the existing FTS5 implementation. Configurations were evaluated with the documented test judgments. The development split was used to choose weights only.

## Actual measured results

Macro averages on the 6-query synthetic test split:

| Configuration | Recall@5 | Recall@10 | MRR | nDCG@10 | Identifier Recall@1 | Mean latency |
|---|---:|---:|---:|---:|---:|---:|
| A. BM25 only | 0.8333 | 0.8333 | 0.8750 | 0.7628 | 0.1667 | 15.05 ms |
| B. BGE-M3 dense only | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0.1667 | 737.83 ms |
| C. BM25 + BGE-M3 + RRF | 1.0000 | 1.0000 | 0.9167 | 0.9117 | 0.1667 | 753.02 ms |
| D. C + actual IndicXlit retrieval | Not available | Not available | Not available | Not available | Not available | Not available |
| E. Full classifier / identifier / fusion system | Not available as a complete configuration | | | | | |

Identifier Recall@1 for A–C is only a diagnostic here: those ablation branches intentionally omit the exact-identifier branch. Configuration E cannot be called complete without actual IndicXlit. The application does have an exact identifier path; the model-dependent full configuration has not been measured.

The test set is tiny, and its judgments were authored with the synthetic fixture. These values are a smoke benchmark only and do not support a general retrieval-quality claim.

## RRF versus weighted fusion

Weights were selected on development data only by grid-searching BGE dense weight from 0.0 through 1.0 in 0.1 steps, maximizing nDCG@10 then MRR, with ties preferring lower dense weight. Frozen choice: BM25 0.4, dense 0.6.

| Fusion on held-out synthetic test | Recall@5 | Recall@10 | MRR | nDCG@10 |
|---|---:|---:|---:|---:|
| RRF (k=60) | 1.0000 | 1.0000 | 0.9167 | 0.9117 |
| Weighted BM25/BGE | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

The weighted result is a small-fixture observation, not evidence that weighted fusion is generally better. Both rankings here use only BM25 and BGE. No test query was used to select weights.

## Runtime observations

On this CPU machine, the final benchmark indexing 12 chunks with BGE took 56.11 seconds, including model load; lexical index rebuild took 0.69 seconds. Process RSS rose from 30,081,024 bytes to 2,035,539,968 bytes after dense indexing (delta 2,005,458,944 bytes). Mean query latency was measured after the model was loaded, including local BGE inference. A separate single-run cold-load measurement was 45.67 seconds; timing varies by process and machine load.

## Transliteration and E5 gaps

Actual IndicXlit was unavailable, so transliteration Top-1/Top-5 are null and D/E are not complete measurements. E5 weights did not complete transfer and E5 was not evaluated. There is no BGE-versus-E5 comparison.

`scripts/evaluate_retrieval_dataset.py` writes the raw result JSON to the ignored `reports/retrieval_evaluation_v1.json` when rerun. The test/dev split and judgments remain in the versioned dataset document.
