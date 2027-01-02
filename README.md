# ForensIQ

ForensIQ is a local evidence intake and retrieval prototype using FastAPI, SQLite and React.

## Start the backend

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.api.main:app --reload
```

Open `http://127.0.0.1:8000/docs` for the API.

## Local lexical retrieval

The backend uses its existing `data/forensiq.db`; no second evidence database is created. Build the local derived FTS indexes from extraction records with `POST /api/search/rebuild`, then search with `POST /api/search` and JSON such as `{"query":"phone contact","limit":10}`. Search returns BM25 and trigram branch ranks with the evidence ID, chunk ID, source hash, and character offsets. Unicode normalization is stored in retrieval-owned derived tables; source evidence and extracted text are not rewritten. Chunk offsets are Unicode code-point offsets into the extraction string, inclusive start/exclusive end.

## Optional dense and transliteration dependencies

The current environment has not installed the optional packages in `requirements-retrieval.txt`, and no local model directories were found. Dense and IndicXlit branches report unavailability instead of downloading a model or substituting a remote service.

Acquire dependencies and model files before offline deployment. Set `FORENSIQ_BGE_M3_PATH` and `FORENSIQ_E5_LARGE_PATH` to local directories; optional vector indexes are stored under `FORENSIQ_INDEX_DIR` (default `data/index`). Dense indexing uses BGE-M3 by default and an exact FAISS IndexFlatIP. E5 uses `query:` and `passage:` prefixes. Environment variables `HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1` are set before local model load.

AI4Bharat IndicXlit's documented Python interface is `XlitEngine` with `translit_word(..., lang_code="ml", topk=...)`; returned candidates do not include confidence scores in that API. The upstream model artifacts are Fairseq checkpoints. The repository did not show a documented CTranslate2 conversion path, so this project does not claim CTranslate2 compatibility or use it. See the [IndicXlit Python API](https://github.com/AI4Bharat/IndicXlit/blob/master/app/README.md) and [model generation format](https://github.com/AI4Bharat/IndicXlit/blob/master/README.md).

## Tests

```powershell
.\.venv\Scripts\python.exe -m compileall -q backend tests
.\.venv\Scripts\python.exe -m pytest -q
```

Automated tests use synthetic evidence and temporary SQLite files. The real HTTP tests bind a Uvicorn server to loopback only.
