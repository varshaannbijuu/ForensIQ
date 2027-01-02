# Evidence deletion and recovery

Deletion is an audited removal of records from ForensIQ. It is not a verified destruction of original source files. The application preserves upload copies and external source files; administrators remain responsible for any separate storage-retention policy.

## Folder grouping

Schema migration 3 adds `evidence_folders` and persists `folder_id` plus `relative_path` on evidence rows. Folder uploads retain nested relative paths under one group. Authorized scans group evidence under a stable ID for the scanned root. Migration 3 also recovers folder IDs from existing `folder_<id>` upload paths where possible. Files in a folder are deleted as one group; the UI offers no per-file deletion control within that workflow.

## Confirmation phrases and endpoints

| Operation | Endpoint | Required JSON confirmation |
|---|---|---|
| Delete complete folder | `POST /api/folders/{folder_id}/delete` | `{"confirm":"DELETE FOLDER {folder_id} ({count})"}` |
| Delete standalone evidence | `POST /api/evidence/{evidence_id}/delete` | `{"confirm":"DELETE EVIDENCE {evidence_id}"}` |
| Clear all evidence | `POST /api/evidence/clear` | `{"confirm":"CLEAR ALL EVIDENCE ({count})"}` |

The folder preview `GET /api/folders/{folder_id}` reports its count and case associations. Clear All preserves cases, configuration, and audit history. The UI asks for a warning confirmation and then exact typed confirmation. Wrong or cancelled confirmations do not mutate records.

## Cleanup and audit behavior

The relational deletion transaction records a JSON audit event with the operation, affected IDs, hashes, case IDs, folder ID, timestamp, initiating identity label, and `source_files_preserved: true`. Existing audit rows remain after evidence removal. There is no authenticated user system, so the actor is recorded as `local_operator (unauthenticated)`; this is not tamper-proof audit storage.

The same transaction removes extraction records, chunks, retrieval metadata, vector mappings, normalized lexical documents, and both FTS5 rows. Afterwards, lexical indexes are rebuilt and existing dense model indexes are rebuilt from surviving chunks. Empty dense corpora remove their FAISS and metadata files. `retrieval_index_state` is set to `needs_repair` before deleting records and becomes `ready` only after a successful rebuild. Dense search refuses results while an index is rebuilding or needs repair.

If an API deletion returns HTTP 503 with an index-repair message, the relational removal and audit event have already committed; the source files remain. Dense retrieval is blocked for the failed model. After restoring its local model/runtime, run:

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/search/rebuild
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/search/rebuild-vectors -ContentType 'application/json' -Body '{"model":"bge-m3"}'
```

For E5, repeat the vector rebuild with `multilingual-e5-large` only after its local weights and runtime are available. A database backup made before deletion is the recovery path for deleted application records; filesystem originals are deliberately not removed by these operations. Do not restore a DB snapshot over a newer active database without first stopping the API and preserving the current DB and index directory.

## Protection limits

There is no account authorization, legal hold, or case-retention mechanism in the current repository. Accordingly, the API is available to the local application caller and cannot enforce investigator-specific access or retention policy. Original source files are never unlinked by these endpoints. Read-only filesystem flags do not make files immutable or write-once.
