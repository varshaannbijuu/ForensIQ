# Local model environment diagnosis

## Environment observed

Checked on this Windows machine during Phase 8. The project environment and system Python are separate; the application and tests use `.venv`.

| Component | Project `.venv` | System Python |
|---|---|---|
| Interpreter | `D:\projects\forensiq-local\ForensIQ\.venv\Scripts\python.exe` | `C:\Program Files\Python312\python.exe` |
| Python | 3.12.4 x64 | 3.12.4 x64 |
| Torch | 2.16.0+cpu; CUDA unavailable | 2.9.1+cpu; CUDA unavailable |
| FAISS | faiss-cpu 1.16.1 | faiss-cpu 1.15.1 |
| FlagEmbedding | 1.4.2 | 1.4.2 |
| sentence-transformers | 6.3.0 | 5.1.2 |
| Transformers | 5.27.1 | 4.57.1 |
| CTranslate2 | absent | 4.6.3 |
| IndicXlit / Fairseq | absent | absent |
| HTTPX | absent | 0.28.1 |
| FastAPI / Starlette | 0.168.0 / 1.10.0 | checked separately; not used for project tests |

`.venv\Scripts\python.exe -m pip check` reports no broken requirements. The tested model path uses the `.venv` versions above. BGE-M3 loaded and generated actual vectors with that exact stack. FAISS native code works in a direct process and pytest, but the documented Windows workaround is required: `$env:KMP_DUPLICATE_LIB_OK='TRUE'` and pytest `-s`.

## Compatibility findings

- BGE-M3 uses FlagEmbedding, PyTorch and Transformers. The project `.venv` combination above loaded the official pinned checkpoint on CPU and returned finite, normalized 1,024-dimensional vectors. No CUDA device is available.
- multilingual-e5-large uses sentence-transformers, PyTorch and Transformers and is local-loadable through the existing E5 adapter. Its 2.24 GB weight file remained a zero-byte incomplete file after the resumable transfer attempt; inference is unverified until checksum validation succeeds.
- `ai4bharat-transliteration==1.1.3` pulls Fairseq from source on this environment. The attempted install failed during Fairseq metadata generation because `fairseq/version.txt` was missing. IndicXlit and Fairseq are absent from both interpreters.
- CTranslate2 4.6.3 is available only in system Python. IndicXlit's published workflow uses Fairseq checkpoints and Fairseq generation; no supported conversion was found. No conversion was forced.
- `wsl --list --quiet` returns `Wsl/ E_ACCESSDENIED`; no WSL2 environment was available to test. This did not justify migrating the application or changing system settings.
- No special Windows native dependency was required for the working BGE/FAISS test beyond the existing installed wheels. Native FAISS pytest capture issue and workaround are recorded above.

## Recommended environment arrangement

Keep FastAPI and all tested retrieval packages in the existing project `.venv`. Keep weights under ignored `models/` (or point `FORENSIQ_BGE_M3_PATH` / `FORENSIQ_E5_LARGE_PATH` to an external local directory). Do not import system Python packages into the project environment. Keep IndicXlit isolated until a supported Python/Fairseq combination is available; a WSL2 setup would require a separately approved and installed distro, which was not available during this task.

## Commands

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-retrieval.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -c "import sys, torch, faiss; print(sys.executable, torch.__version__, torch.cuda.is_available(), faiss.__version__)"
$env:KMP_DUPLICATE_LIB_OK = 'TRUE'
.\.venv\Scripts\python.exe -m pytest -s -q
```

Core optional retrieval pins are in `requirements-retrieval.txt`. The incompatible IndicXlit install is kept separate in `requirements-indicxlit.txt` so a failed Fairseq build cannot block the application or embedding runtime.
