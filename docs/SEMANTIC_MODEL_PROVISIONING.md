# Semantic model provisioning

## BGE-M3: provisioned and inference tested

- Repository: `BAAI/bge-m3`
- Revision: `5617a9f61b028005a4858fdac845db406aefb181`
- Local directory: `models/bge-m3` (ignored by Git)
- Runtime: project `.venv`, FlagEmbedding 1.4.2, Transformers 5.27.1, Torch 2.16.0+cpu, CPU-only
- Main weight: `pytorch_model.bin`, 2,271,145,830 bytes
- SHA-256: `b5e0ce3470abf5ef3831aa1bd5553b486803e83251590ab7ff35a117cf6aad38`
- Digest and size match the public Hugging Face model manifest. The directory has the model config, tokenizer and pooling metadata required by this implementation.
- `HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1` were set during actual load and inference. The app does not download on startup.

Actual BGE inference returned shape `(4, 1024)`, finite values and L2 norms of 1.0 for English, Malayalam and Manglish examples. On this CPU test, loading took 45.67 seconds; encoding four passages took 2.36 seconds; encoding two queries took 1.32 seconds. Observed process RSS was 0.031 GB before model load, 0.727 GB immediately after load and 1.863 GB after inference. These are single-run machine-specific observations, not capacity guarantees.

Cosine checks gave 0.8810 for an email/bank-transfer paraphrase pair and 0.5076 for email versus unrelated road-collision text. English and Malayalam descriptions of a road collision scored 0.8712. The English email query retrieved its email passage first, and the road query retrieved the English road passage first.

## multilingual-e5-large: incomplete / inference not verified

- Repository: `intfloat/multilingual-e5-large`
- Pinned revision: `3d7cfbdacd47fdda877c5cd8a79fbcc4f2a574f3`
- Main artifact: `model.safetensors`, 2,239,611,368 bytes
- Published SHA-256: `020afdebf2762b29fcaf286629a96c3b3b65af241f6a08226b1cfee60a21def6`
- The official Hugging Face resumable `snapshot_download` fetched the small files but left a zero-byte `.incomplete` weight file. A direct 1 MiB range request succeeded at about 0.24 MB/s, implying about 2.7 hours for the main artifact at that observed rate alone. The transfer was stopped; E5 remains unprovisioned until exact size/SHA-256 validation and local-only inference pass.

## Resumable provisioning commands

Hugging Face's `local_dir` mode stores download metadata under `.cache/huggingface` and avoids fetching unchanged completed files. Repeat the command after a network interruption; verify large-file size and SHA-256 against the pinned manifest before using it. Official docs: [Hub download guide](https://huggingface.co/docs/huggingface_hub/main/guides/download), [Hub CLI guide](https://huggingface.co/docs/huggingface_hub/guides/cli).

```powershell
$env:HF_HUB_DISABLE_XET = '1'
.\.venv\Scripts\python.exe -c "from huggingface_hub import snapshot_download; print(snapshot_download('BAAI/bge-m3', revision='5617a9f61b028005a4858fdac845db406aefb181', local_dir='models/bge-m3', allow_patterns=['pytorch_model.bin','config.json','tokenizer.json','tokenizer_config.json','special_tokens_map.json','sentencepiece.bpe.model','modules.json','sentence_bert_config.json','config_sentence_transformers.json','1_Pooling/config.json','colbert_linear.pt','sparse_linear.pt']))"
.\.venv\Scripts\python.exe -c "from huggingface_hub import snapshot_download; print(snapshot_download('intfloat/multilingual-e5-large', revision='3d7cfbdacd47fdda877c5cd8a79fbcc4f2a574f3', local_dir='models/multilingual-e5-large', allow_patterns=['model.safetensors','config.json','tokenizer.json','tokenizer_config.json','special_tokens_map.json','sentencepiece.bpe.model','modules.json','sentence_bert_config.json','config_sentence_transformers.json','1_Pooling/config.json']))"
```

Use `HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1` only after provisioning to verify local-only loading. Never run a model download from application startup. The download endpoint is public and no token was used. The transfer speed measured earlier was about 0.4 MB/s for a 1 MiB range request; a multi-gigabyte model can therefore take a long time on this connection.
