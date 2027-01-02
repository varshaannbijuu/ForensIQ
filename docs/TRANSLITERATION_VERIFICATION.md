# Transliteration verification

**Status: adapter implemented; real IndicXlit inference and retrieval are not available in this environment.**

The genuine Python dependency attempted was `ai4bharat-transliteration==1.1.3`. It failed while building Fairseq metadata because `fairseq/version.txt` was missing. The project `.venv` remains usable and its BGE/FAISS retrieval succeeds. CTranslate2 4.6.3 is not a verified replacement: no supported IndicXlit checkpoint conversion was established, and no conversion was attempted.

The adapter in `backend/retrieval/transliteration.py` keeps the original query, shields email/phone/hash/case-like identifiers, skips existing Malayalam tokens, requests up to five word candidates, and leaves candidate confidence null because this API's result supplies candidate strings without a confidence field. The hybrid path searches generated candidates through BM25; when the adapter raises `TransliterationUnavailable`, the existing bounded edit-distance branch remains available.

No actual conversions were recorded for `ente veetil mail vannu`, mixed-language phrases, protected identifiers or invalid inputs. The fake-engine adapter unit test only validates orchestration and identifier shielding. The dataset benchmark correctly reports transliteration Top-1/Top-5 as unavailable rather than zero-valued model results.

Upstream material reviewed: [AI4Bharat IndicXlit README](https://github.com/AI4Bharat/IndicXlit), including its local Fairseq artifact and inference guidance. An isolated Linux/WSL2 runtime is a candidate only after a WSL distro is available and the supported dependency/checkpoint sequence is verified. This machine denied WSL distro enumeration, so that alternative was not provisioned or tested.
