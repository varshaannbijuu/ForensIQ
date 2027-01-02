# Semantic retrieval verification

## BGE-M3 status

| Gate | Result |
|---|---|
| Implemented | Existing local-only BGE-M3 adapter and IndexFlatIP path; metadata now records type, vector count, dimensions, revision, normalization, mapping version, chunk fingerprint and FAISS file SHA-256. |
| Provisioned | Yes. The 2,271,145,830-byte checkpoint SHA-256 matches the pinned public manifest. |
| Loaded | Yes, with `HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1` in project `.venv`. |
| Inference tested | Yes, actual English, Malayalam and Manglish text produced finite L2-normalized 1,024-dimensional embeddings. |
| Integrated | Yes, actual BGE vectors were indexed in FAISS and queried through the dense retrieval path. |
| Verified | Yes for the synthetic integration fixture: saved/reloaded index, stable chunk mapping and evidence provenance passed. Not a real case corpus validation. |

The actual BGE-to-FAISS test is `tests/test_retrieval_models.py::test_bge_actual_embeddings_faiss_semantic_search_and_provenance`. It uses three synthetic evidence records and verifies real model embedding, index creation, semantic query, evidence ID, source hash and source reference. A separate FAISS test verifies checksum rejection after corrupting a persisted index.

## Index safety behavior

Index metadata pins the model revision and records `IndexFlatIP`, vector count, `l2-float32-v1`, `chunk_id-position-v1`, a SHA-256 fingerprint over ordered chunk IDs/text, and an SHA-256 digest over the serialized FAISS file. Search refuses a file-hash mismatch, invalid metadata, inconsistent count, stale chunk content, incompatible config or missing/stale mapping and requests a rebuild. Index files and metadata are written to temporary files and replaced.

The revision is read from the single Hugging Face `local_dir` cache tree revision when present; `FORENSIQ_BGE_M3_REVISION` / `FORENSIQ_E5_LARGE_REVISION` can explicitly override it. A custom model directory without snapshot metadata or an override is marked `local-unversioned` rather than assigned a guessed revision.

The index is exact and in memory on reload; chunks and vector position mappings remain in SQLite. Every returned dense hit is joined back to the authoritative chunk/evidence record and retains the source hash and reference. Rebuild remains explicit through the vector-index endpoint; startup does not download or build model artifacts.

## Run the real BGE integration and regression suite

```powershell
$env:KMP_DUPLICATE_LIB_OK = 'TRUE'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
.\.venv\Scripts\python.exe -m pytest -s -q tests/test_retrieval_models.py
.\.venv\Scripts\python.exe -m pytest -s -q
```

The E5-parametrized model integration is expected to skip until E5 weights pass manifest size/SHA verification. That skip must remain visible.

## Offline verification limits

The BGE inference command ran with Hugging Face/Transformers offline flags and loaded from the configured local directory. This proves that this invocation did not need a Hub fetch to load the model. It does not prove that all application traffic is offline: no OS firewall, process-level network monitor or controlled outbound-denial run was performed. Do not claim full offline acceptance from the environment-variable test alone.
