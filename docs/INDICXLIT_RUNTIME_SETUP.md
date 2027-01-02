# IndicXlit runtime setup status

## What was checked

The official AI4Bharat repository describes IndicXlit as a word-level transliteration model, links a Python interface, and documents Fairseq generation/checkpoint artifacts. Its repository setup instructions install Indic NLP tools and Fairseq from source; the published runtime model is a Fairseq checkpoint. [Official IndicXlit repository and README](https://github.com/AI4Bharat/IndicXlit).

The attempted `ai4bharat-transliteration==1.1.3` installation in Windows Python 3.12 failed while generating Fairseq package metadata: `FileNotFoundError: fairseq/version.txt`. The package and Fairseq are absent from both the project `.venv` and system Python. `wsl --list --quiet` returned `Wsl/ E_ACCESSDENIED`; no WSL2 distro could be inspected or used. There is no real inference result in this environment.

The attempted package command was `.venv\Scripts\python.exe -m pip install -r requirements-indicxlit.txt`. Do not repeat it in the main environment until the Fairseq packaging failure is resolved in a separate compatible environment.

CTranslate2 4.6.3 exists in system Python only. No supported Fairseq-to-CTranslate2 conversion for the AI4Bharat checkpoint was established from upstream documentation. This report does not propose or claim a conversion.

## Required arrangement if activation proceeds

Use a separate, locally installed Linux/WSL2 environment only after a WSL distro is available. Keep the FastAPI project in its existing Windows `.venv`. The transliteration side must load a pinned local checkpoint with network disabled after explicit provisioning. Before choosing a local subprocess boundary, confirm that the official Python interface runs with the selected Python and Fairseq versions; do not expose an unauthenticated public service. If a subprocess is required, bind only to loopback and validate request length, JSON shape, candidate count and timeout.

The current application adapter already limits candidates, shields identifiers and represents unknown scores as `null`. It can only become operational after a genuine `XlitEngine("ml")` instance and local model assets load. Do not replace it with hosted inference or a hand-written transliteration map.

## Actual test status

- Real Malayalam/Manglish transliteration tests: not run because the package/runtime/checkpoint are unavailable.
- The existing adapter contract test uses a fake engine and is not evidence of inference.
- Dataset transliteration Top-1/Top-5: unavailable; the benchmark output records `null` when IndicXlit cannot initialize.
- Manglish search currently continues with its bounded edit-distance fallback when IndicXlit is unavailable.
