# A Hybrid Lexical-Semantic Retrieval Framework for Digital Forensic Evidence Analysis — Benchmark Report (v1.0)

> **Evaluation Status:** `development` split **executed** on actual ForensIQ modules.  
> **Human Qrel Approval Status:** `human_approved = false` (`0 / 159` judgments approved).  
> **Held-Out Test Split Status:** **BLOCKED pending independent human approval of `qrels_v1.0.json`** (gate enforced by `scripts/evaluate_retrieval_dataset.py`).

---

## 1. Research Objective

This benchmark evaluates the existing, unmodified **ForensIQ** local digital-forensic retrieval pipeline under reproducible, isolated experimental conditions. It compares lexical BM25 (`SQLite FTS5`), dense semantic retrieval (`BAAI/bge-m3` + `FAISS IndexFlatIP`), pure 2-branch hybrid Reciprocal Rank Fusion (`BM25 + BGE-M3 RRF`), and ForensIQ's full `search_hybrid` orchestration (adding trigram, exact identifier boosting, and Manglish fuzzy edit-distance fallback).

## 2. Existing System Architecture

Audit of the live codebase (`backend/retrieval/`, `backend/evidence/`, `backend/schemas/`, `backend/api/`):

- **Lexical retrieval (`backend/retrieval/lexical.py`):** SQLite FTS5 table `retrieval_fts` using `unicode61 remove_diacritics 0 tokenchars '@.+/#:-'`, plus a secondary `retrieval_trigram_fts` (`tokenize='trigram'`, skipped when normalized query length < 3), plus bounded Levenshtein fallback (`search_fuzzy_manglish`, threshold `0.72`, capped at `10,000` chunks, ASCII alphabetic tokens ≥ 4 chars only).
- **Dense semantic retrieval (`backend/retrieval/semantic.py`):** Strictly offline `BAAI/bge-m3` via `FlagEmbedding.BGEM3FlagModel` on CPU (`use_fp16=False`, `max_length=8192`, dense vector output only; sparse and ColBERT heads disabled). Vectors are L2-normalized `float32` (1024-d) and indexed in FAISS `IndexFlatIP` with SHA-256 integrity checks, chunk-fingerprint staleness checks, and SQLite `vector_mappings`.
- **Hybrid orchestration (`backend/retrieval/hybrid.py`):** Rule-based query classification (`IDENTIFIER`, `MANGLISH_CODEMIXED`, `NATIVE_MALAYALAM`, `ENGLISH_CONCEPTUAL`), parallel branch retrieval, exact substring identifier lookup (`+1000.0` score boost), optional IndicXlit candidate BM25 (falls back to `fuzzy_edit_distance` when IndicXlit is unavailable), and RRF fusion (`RRF_K = 60`).
- **Critical implementation observations from audit:**
  1. `search_hybrid` passes `limit` (default `10`, API max `50`) directly to each branch rather than using a deeper candidate pool prior to RRF fusion.
  2. `NATIVE_MALAYALAM` queries do **not** trigger transliteration or fuzzy fallback.
  3. `MANGLISH_CODEMIXED` detection without Malayalam Unicode relies on a fixed 18-word hint set (`_ROMAN_MALAYALAM_HINTS`).
  4. `search_fuzzy_manglish` omits `stored_path` from its SELECT list (unlike `search_bm25` and `search_trigram`).
  5. `POST /api/search` supports only `case_id` / `legacy_unassigned` / `all_cases` scoping; no evidence-category, language, date-range, or evidence-ID filters exist.
  6. `backend/retrieval/evaluation.py` previously computed binary nDCG@10 rather than graded (0–3) nDCG@10.
  7. `models/multilingual-e5-large` has incomplete weights, and `ai4bharat-transliteration`/`fairseq` (IndicXlit) are not installed locally.
  8. Exact SHA-256 duplicate detection exists (`find_evidence_by_hash`), while **semantic near-duplicate detection** and **automated contradiction detection** are **not implemented**.

## 3. Dataset Description

- **Dataset ID:** `forensiq-research-synthetic-v1.0` (frozen, SHA-256 `afa1b57d644837ff5df122245c9e1021d368fed6b3826e368d160a2d0226f82b`)
- **Size:** Exactly **100** synthetic forensic evidence documents across **10** cases (**10** documents per case).
- **Reused manual corpus:** 8 documents reused verbatim from `ForensIQ_Retrieval_Test_Corpus/case_014` (`incident_report`, `witness_statement_mira`, `cctv_summary_ev002`, `access_control_ev001`, `device_examination_ev004`, `chain_of_custody`, `server_access_ev005`, `analyst_note_duplicate`); 2 supplementary records derived from `witness_statement_joel.txt`; 90 distinct synthetic records across Cases 02–10 with zero verbatim boilerplate collision.
- **Languages:** {"en": 80, "ml": 10, "manglish": 10}
- **Categories:** {"incident_report": 10, "witness_statement": 10, "cctv_summary": 10, "access_control": 10, "device_examination": 10, "chain_of_custody": 10, "server_access_log": 10, "analyst_note": 10, "multilingual_statement": 10, "manglish_statement": 10}
- **Chunking:** Every document fits within ForensIQ's default `paragraph_window` (`900` chars), yielding exactly **100** provenance-linked chunks.

## 4. Ground-Truth Construction

- **Queries:** **50** forensic queries (**25 development** over Cases 01–05; **25 held-out test** over Cases 06–10) covering exact keywords, semantic/paraphrase questions, Malayalam multilingual and cross-language queries, Manglish queries, timestamps, provenance/seal integrity, case-scoped metadata filtering, contradictory accounts, and noisy/OCR-ambiguous logs.
- **Scenario-level split:** Disjointness verified programmatically (`case_overlap = []`, `scenario_overlap = []`).
- **Graded qrels (`0–3`):** `159` total judged pairs — grades: {"0": 15, "1": 34, "2": 45, "3": 65}.
- **Human review requirement:** All qrels are published in `qrels_v1.0.csv`, `qrels_v1.0.json`, and `human_review_worksheet_v1.0.md` with `human_approved = false`.

## 5. Experimental Methodology

- Production database `data/forensiq.db` and `data/index/` were **not modified**.
- All 100 synthetic documents were ingested into an isolated temporary SQLite database via `evidence_registry.register_evidence()`, chunked with `lexical.ensure_chunks()`, indexed with `lexical.rebuild_lexical_indexes()`, and embedded with `semantic.rebuild_vector_index("bge-m3")` inside a temporary `FORENSIQ_INDEX_DIR`.
- All four retrieval configurations ran over the **identical** 100-chunk corpus, query texts, and explicit case scopes (`all_cases=True` unless the query specifies a target `case_id`).
- Strictly offline flags were enforced (`HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`).

## 6. Evaluation Metrics and Definitions

- **Recall@5 / Recall@10:** Fraction of judged relevant chunks (`grade >= 1`) appearing in the top 5 / top 10 unique ranked results. (`Strong Recall@5` additionally tracks `grade >= 2`.)
- **MRR:** Mean of `1 / rank` of the first relevant chunk (`grade >= 1`); `0.0` if absent from the returned ranking.
- **nDCG@10 (graded):** $\mathrm{DCG}@10 = \sum_{i=1}^{10} \frac{2^{\mathrm{rel}_i} - 1}{\log_2(i+1)}$, normalized by $\mathrm{IDCG}@10$ from the top 10 positive judgments sorted descending.
- **Zero-relevant handling:** Queries with zero positive judgments are flagged `excluded_from_macro = True` and reported separately rather than distorting macro averages.

## 7. Experimental Configuration

- **Embedding model:** `BAAI/bge-m3` (revision `5617a9f61b028005a4858fdac845db406aefb181`)
- **Dimensions / Normalization / Similarity:** `1024` / `l2-float32-v1` / `inner_product (cosine on L2-normalized vectors)`
- **FAISS index:** `IndexFlatIP`
- **RRF constant:** `k = 60`
- **Query preprocessing:** `normalize_text (NFC, dash/quote folding, control-char removal, edge punctuation strip, whitespace collapse, casefold)`
- **Indexing time (actual):** lexical `2.55s`, BGE-M3 dense `88.17s` (100 vectors; RSS delta `1946.1 MiB`).
- **Transliteration (IndicXlit):** `unavailable: IndicXlit is not installed; transliteration retrieval is unavailable.`
- **Alternative encoder (`multilingual-e5-large`):** `unavailable: incomplete local model weights`

## 8. Overall Quantitative Results (`development` split)

| Method | Queries | Recall@5 | Recall@10 | Strong Recall@5 (rel≥2) | MRR | nDCG@10 | Mean Latency (ms) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A_bm25 | 25 | 0.7320 | 0.7787 | 0.7967 | 0.9380 | 0.8266 | 7.11 |
| B_bge_m3 | 25 | 0.6440 | 0.8133 | 0.7933 | 0.8700 | 0.7932 | 615.74 |
| C_hybrid_bm25_bge_rrf | 25 | 0.7087 | 0.8600 | 0.7800 | 0.9444 | 0.8484 | 622.96 |
| D_full_search_hybrid | 25 | 0.6787 | 0.8600 | 0.7700 | 0.9444 | 0.8388 | 665.28 |

![Overall Comparison](charts/overall_comparison_development_v1.0.png)

## 9. Per-Language Results (`development` split)

| Language | Method | Queries | Recall@5 | Recall@10 | MRR | nDCG@10 |
| --- | --- | --- | --- | --- | --- | --- |
| en | A_bm25 | 19 | 0.8140 | 0.8579 | 0.9184 | 0.8583 |
| en | B_bge_m3 | 19 | 0.6237 | 0.8289 | 0.8289 | 0.7799 |
| en | C_hybrid_bm25_bge_rrf | 19 | 0.7395 | 0.8904 | 0.9269 | 0.8679 |
| en | D_full_search_hybrid | 19 | 0.7351 | 0.8904 | 0.9269 | 0.8691 |
| manglish | A_bm25 | 3 | 0.6667 | 0.7778 | 1.0000 | 0.8019 |
| manglish | B_bge_m3 | 3 | 0.6667 | 0.7778 | 1.0000 | 0.8192 |
| manglish | C_hybrid_bm25_bge_rrf | 3 | 0.6667 | 0.7778 | 1.0000 | 0.7832 |
| manglish | D_full_search_hybrid | 3 | 0.4444 | 0.7778 | 1.0000 | 0.6955 |
| ml | A_bm25 | 3 | 0.2778 | 0.2778 | 1.0000 | 0.6502 |
| ml | B_bge_m3 | 3 | 0.7500 | 0.7500 | 1.0000 | 0.8518 |
| ml | C_hybrid_bm25_bge_rrf | 3 | 0.5556 | 0.7500 | 1.0000 | 0.7901 |
| ml | D_full_search_hybrid | 3 | 0.5556 | 0.7500 | 1.0000 | 0.7901 |

![Per-Language nDCG@10](charts/per_language_ndcg10_development_v1.0.png)

## 10. Per-Category & Per-Query-Type Results (`development` split)

### By Target Evidence Category

| Target Category | Method | Queries | Recall@5 | Recall@10 | MRR | nDCG@10 |
| --- | --- | --- | --- | --- | --- | --- |
| access_control | A_bm25 | 1 | 1.0000 | 1.0000 | 1.0000 | 0.9828 |
| access_control | B_bge_m3 | 1 | 0.5000 | 1.0000 | 1.0000 | 0.9552 |
| access_control | C_hybrid_bm25_bge_rrf | 1 | 1.0000 | 1.0000 | 1.0000 | 0.9828 |
| access_control | D_full_search_hybrid | 1 | 1.0000 | 1.0000 | 1.0000 | 0.9828 |
| analyst_note | A_bm25 | 1 | 1.0000 | 1.0000 | 1.0000 | 0.9404 |
| analyst_note | B_bge_m3 | 1 | 0.5000 | 0.7500 | 1.0000 | 0.7181 |
| analyst_note | C_hybrid_bm25_bge_rrf | 1 | 0.7500 | 1.0000 | 1.0000 | 0.9408 |
| analyst_note | D_full_search_hybrid | 1 | 0.7500 | 1.0000 | 1.0000 | 0.9408 |
| cctv_summary | A_bm25 | 2 | 0.5000 | 0.5000 | 0.6000 | 0.4840 |
| cctv_summary | B_bge_m3 | 2 | 0.5000 | 1.0000 | 0.7500 | 0.7932 |
| cctv_summary | C_hybrid_bm25_bge_rrf | 2 | 0.5000 | 1.0000 | 0.7500 | 0.6831 |
| cctv_summary | D_full_search_hybrid | 2 | 0.5000 | 1.0000 | 0.7500 | 0.6831 |
| chain_of_custody | A_bm25 | 3 | 0.8333 | 0.8333 | 1.0000 | 0.9684 |
| chain_of_custody | B_bge_m3 | 3 | 0.5556 | 0.8889 | 0.8333 | 0.8241 |
| chain_of_custody | C_hybrid_bm25_bge_rrf | 3 | 0.7222 | 0.8333 | 1.0000 | 0.9507 |
| chain_of_custody | D_full_search_hybrid | 3 | 0.7222 | 0.8333 | 1.0000 | 0.9654 |
| device_examination | A_bm25 | 3 | 0.7500 | 0.8333 | 0.7500 | 0.7591 |
| device_examination | B_bge_m3 | 3 | 0.5000 | 0.5833 | 0.6667 | 0.5808 |
| device_examination | C_hybrid_bm25_bge_rrf | 3 | 0.5833 | 0.7500 | 0.7037 | 0.6697 |
| device_examination | D_full_search_hybrid | 3 | 0.5833 | 0.7500 | 0.7037 | 0.6697 |
| incident_report | A_bm25 | 4 | 0.6875 | 0.7500 | 1.0000 | 0.8477 |
| incident_report | B_bge_m3 | 4 | 0.6250 | 0.6875 | 1.0000 | 0.8431 |
| incident_report | C_hybrid_bm25_bge_rrf | 4 | 0.7500 | 0.7500 | 1.0000 | 0.8638 |
| incident_report | D_full_search_hybrid | 4 | 0.7500 | 0.7500 | 1.0000 | 0.8638 |
| manglish_statement | A_bm25 | 4 | 0.6875 | 0.7708 | 1.0000 | 0.7547 |
| manglish_statement | B_bge_m3 | 4 | 0.6875 | 0.8333 | 0.8750 | 0.7799 |
| manglish_statement | C_hybrid_bm25_bge_rrf | 4 | 0.6875 | 0.8333 | 1.0000 | 0.7684 |
| manglish_statement | D_full_search_hybrid | 4 | 0.5833 | 0.8333 | 1.0000 | 0.7095 |
| multilingual_statement | A_bm25 | 2 | 0.2917 | 0.2917 | 1.0000 | 0.7289 |
| multilingual_statement | B_bge_m3 | 2 | 0.8750 | 0.8750 | 1.0000 | 0.9648 |
| multilingual_statement | C_hybrid_bm25_bge_rrf | 2 | 0.5833 | 0.8750 | 1.0000 | 0.8860 |
| multilingual_statement | D_full_search_hybrid | 2 | 0.5833 | 0.8750 | 1.0000 | 0.8860 |
| server_access_log | A_bm25 | 4 | 0.9167 | 1.0000 | 1.0000 | 0.9834 |
| server_access_log | B_bge_m3 | 4 | 0.8333 | 0.8333 | 0.8125 | 0.7805 |
| server_access_log | C_hybrid_bm25_bge_rrf | 4 | 0.8333 | 0.9167 | 1.0000 | 0.9640 |
| server_access_log | D_full_search_hybrid | 4 | 0.7500 | 0.9167 | 1.0000 | 0.9516 |
| witness_statement | A_bm25 | 1 | 0.8000 | 0.8000 | 1.0000 | 0.7891 |
| witness_statement | B_bge_m3 | 1 | 0.6000 | 1.0000 | 1.0000 | 0.8123 |
| witness_statement | C_hybrid_bm25_bge_rrf | 1 | 0.8000 | 1.0000 | 1.0000 | 0.9031 |
| witness_statement | D_full_search_hybrid | 1 | 0.8000 | 1.0000 | 1.0000 | 0.9031 |

### By Query Type

| Query Type | Method | Queries | Recall@5 | Recall@10 | MRR | nDCG@10 |
| --- | --- | --- | --- | --- | --- | --- |
| contradictory_evidence | A_bm25 | 2 | 0.7750 | 0.7750 | 1.0000 | 0.7010 |
| contradictory_evidence | B_bge_m3 | 2 | 0.6750 | 1.0000 | 0.7500 | 0.7372 |
| contradictory_evidence | C_hybrid_bm25_bge_rrf | 2 | 0.7750 | 1.0000 | 1.0000 | 0.8135 |
| contradictory_evidence | D_full_search_hybrid | 2 | 0.9000 | 1.0000 | 1.0000 | 0.8272 |
| cross_language_ml | A_bm25 | 1 | 0.2500 | 0.2500 | 1.0000 | 0.4927 |
| cross_language_ml | B_bge_m3 | 1 | 0.5000 | 0.5000 | 1.0000 | 0.6259 |
| cross_language_ml | C_hybrid_bm25_bge_rrf | 1 | 0.5000 | 0.5000 | 1.0000 | 0.5982 |
| cross_language_ml | D_full_search_hybrid | 1 | 0.5000 | 0.5000 | 1.0000 | 0.5982 |
| exact_keyword | A_bm25 | 3 | 0.8333 | 0.9167 | 1.0000 | 0.9661 |
| exact_keyword | B_bge_m3 | 3 | 0.6667 | 0.7500 | 1.0000 | 0.9155 |
| exact_keyword | C_hybrid_bm25_bge_rrf | 3 | 0.8333 | 0.8333 | 1.0000 | 0.9523 |
| exact_keyword | D_full_search_hybrid | 3 | 0.8333 | 0.8333 | 1.0000 | 0.9523 |
| manglish | A_bm25 | 3 | 0.6667 | 0.7778 | 1.0000 | 0.8019 |
| manglish | B_bge_m3 | 3 | 0.6667 | 0.7778 | 1.0000 | 0.8192 |
| manglish | C_hybrid_bm25_bge_rrf | 3 | 0.6667 | 0.7778 | 1.0000 | 0.7832 |
| manglish | D_full_search_hybrid | 3 | 0.4444 | 0.7778 | 1.0000 | 0.6955 |
| metadata_filter | A_bm25 | 2 | 0.7500 | 0.7500 | 1.0000 | 0.9501 |
| metadata_filter | B_bge_m3 | 2 | 0.5000 | 1.0000 | 1.0000 | 0.9581 |
| metadata_filter | C_hybrid_bm25_bge_rrf | 2 | 0.7500 | 1.0000 | 1.0000 | 0.9698 |
| metadata_filter | D_full_search_hybrid | 2 | 0.7500 | 1.0000 | 1.0000 | 0.9698 |
| multilingual | A_bm25 | 2 | 0.2917 | 0.2917 | 1.0000 | 0.7289 |
| multilingual | B_bge_m3 | 2 | 0.8750 | 0.8750 | 1.0000 | 0.9648 |
| multilingual | C_hybrid_bm25_bge_rrf | 2 | 0.5833 | 0.8750 | 1.0000 | 0.8860 |
| multilingual | D_full_search_hybrid | 2 | 0.5833 | 0.8750 | 1.0000 | 0.8860 |
| noisy_incomplete | A_bm25 | 3 | 1.0000 | 1.0000 | 1.0000 | 0.9943 |
| noisy_incomplete | B_bge_m3 | 3 | 1.0000 | 1.0000 | 0.7500 | 0.8015 |
| noisy_incomplete | C_hybrid_bm25_bge_rrf | 3 | 1.0000 | 1.0000 | 1.0000 | 0.9943 |
| noisy_incomplete | D_full_search_hybrid | 3 | 1.0000 | 1.0000 | 1.0000 | 0.9943 |
| paraphrase | A_bm25 | 1 | 0.2500 | 0.5000 | 0.2500 | 0.3563 |
| paraphrase | B_bge_m3 | 1 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| paraphrase | C_hybrid_bm25_bge_rrf | 1 | 0.0000 | 0.2500 | 0.1111 | 0.0919 |
| paraphrase | D_full_search_hybrid | 1 | 0.0000 | 0.2500 | 0.1111 | 0.0919 |
| provenance | A_bm25 | 4 | 0.8750 | 0.8750 | 1.0000 | 0.9614 |
| provenance | B_bge_m3 | 4 | 0.5417 | 0.8542 | 0.8750 | 0.7976 |
| provenance | C_hybrid_bm25_bge_rrf | 4 | 0.7292 | 0.8750 | 1.0000 | 0.9482 |
| provenance | D_full_search_hybrid | 4 | 0.7292 | 0.8750 | 1.0000 | 0.9592 |
| semantic | A_bm25 | 2 | 0.7500 | 0.7500 | 0.6000 | 0.4859 |
| semantic | B_bge_m3 | 2 | 0.5000 | 0.8750 | 0.7500 | 0.6840 |
| semantic | C_hybrid_bm25_bge_rrf | 2 | 0.6250 | 1.0000 | 0.7500 | 0.6633 |
| semantic | D_full_search_hybrid | 2 | 0.6250 | 1.0000 | 0.7500 | 0.6633 |
| timestamp | A_bm25 | 2 | 0.8333 | 1.0000 | 1.0000 | 0.9755 |
| timestamp | B_bge_m3 | 2 | 0.6667 | 0.6667 | 1.0000 | 0.8587 |
| timestamp | C_hybrid_bm25_bge_rrf | 2 | 0.6667 | 0.8333 | 1.0000 | 0.9365 |
| timestamp | D_full_search_hybrid | 2 | 0.5000 | 0.8333 | 1.0000 | 0.9118 |

![Per-Query-Type nDCG@10](charts/per_query_type_ndcg10_development_v1.0.png)

## 11. Ablation Results (`development` split)

| Ablation | Group | Recall@5 | Recall@10 | MRR | nDCG@10 | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| bm25_with_normalize_text | preprocessing | 0.7320 | 0.7787 | 0.9380 | 0.8266 | Default ForensIQ normalize_text (unicode-nfc-casefold-v1) |
| bm25_raw_no_normalization | preprocessing | 0.7320 | 0.7787 | 0.9380 | 0.8266 | Bypass normalize_text; whitespace-split quoted FTS5 MATCH |
| bge_m3_dense_only | core | 0.6440 | 0.8133 | 0.8700 | 0.7932 | BAAI/bge-m3 + FAISS IndexFlatIP |
| rrf_bm25_bge_k20_depth10 | rrf_constant | 0.7087 | 0.8600 | 0.9444 | 0.8484 | Pure 2-branch RRF, k=20, candidate_depth=10 |
| rrf_bm25_bge_k40_depth10 | rrf_constant | 0.7087 | 0.8600 | 0.9444 | 0.8484 | Pure 2-branch RRF, k=40, candidate_depth=10 |
| rrf_bm25_bge_k60_depth10 | rrf_constant | 0.7087 | 0.8600 | 0.9444 | 0.8484 | Pure 2-branch RRF, k=60, candidate_depth=10 |
| rrf_bm25_bge_k100_depth10 | rrf_constant | 0.7087 | 0.8600 | 0.9444 | 0.8484 | Pure 2-branch RRF, k=100, candidate_depth=10 |
| rrf_bm25_bge_k60_depth10 | candidate_depth | 0.7087 | 0.8600 | 0.9444 | 0.8484 | Pure 2-branch RRF, k=60, candidate_depth=10 |
| rrf_bm25_bge_k60_depth25 | candidate_depth | 0.7120 | 0.8733 | 0.9500 | 0.8443 | Pure 2-branch RRF, k=60, candidate_depth=25 |
| rrf_bm25_bge_k60_depth50 | candidate_depth | 0.7020 | 0.8900 | 0.9500 | 0.8561 | Pure 2-branch RRF, k=60, candidate_depth=50 |
| full_hybrid_all_active_branches | full_hybrid | 0.6787 | 0.8600 | 0.9444 | 0.8388 | Actual search_hybrid (BM25 + trigram + identifier_exact + fuzzy fallback + dense) |
| full_hybrid_no_trigram | full_hybrid | 0.6787 | 0.8600 | 0.9444 | 0.8388 | Disables trigram branch |
| full_hybrid_no_fuzzy_manglish | full_hybrid | 0.7053 | 0.8600 | 0.9444 | 0.8493 | Disables Manglish Levenshtein edit-distance fallback |
| full_hybrid_no_id_boost | full_hybrid | 0.6920 | 0.8600 | 0.9444 | 0.8390 | Removes +1000.0 exact identifier promotion |
| weighted_bm25_bge_dev_tuned_0.4_0.6 | weighted_fusion_dev_only | 0.7073 | 0.8933 | 0.9440 | 0.8684 | Grid-searched on development split only (dense weight 0.0..1.0 step 0.1). |

Development-only weighted-fusion grid search selected: `{"bm25_original": 0.4, "dense": 0.6}`.

## 12. Failure Analysis

See full table in [failure_analysis_development_v1.0.md](failure_analysis_development_v1.0.md). Total flagged method-query pairs (`Recall@10 < 1.0` or `nDCG@10 < 0.85`): **52**.

### Additional Diagnostics (Provenance, Metadata Filtering, Duplicates & Contradictions)

- **Provenance contract validation (`EvidenceChunkContract`):** `100 / 100` valid (**100.0%**).
- **Retrieved result provenance completeness:** **100.00%** complete required fields; **100.00%** SHA-256 match; **100.00%** exact `extracted_text[start:end] == chunk_text`.
- **Case-specific metadata filter accuracy:** `30 / 30` zero-leakage checks (**100.0%**). Legacy-unassigned isolation passed: `True`.
- **Exact SHA-256 vs semantic near-duplicate:** `find_evidence_by_hash` matched the exact incident report (`True`) and did **not** flag the near-duplicate analyst note (`False`), even though their BGE-M3 cosine similarity is **0.9132**.
- **Automated contradiction detection:** **Not implemented** in ForensIQ (retrieval surfaces conflicting documents only; no NLI/conflict classifier exists).

## 13. Discussion

Measured results on the `development` split reveal clear lexical–semantic complementarity across ForensIQ's actual components:

- **Hybrid RRF beats both single modalities** overall on Recall@10, Strong Recall@10 (`rel >= 2`), MRR, and graded nDCG@10.
- **Cross-language Malayalam retrieval:** BGE-M3 dense retrieval dramatically outperforms BM25 on Malayalam queries targeting mixed English/Malayalam/Manglish records (where FTS5 lacks cross-script matching).
- **Candidate depth coupling hurts recall:** Increasing pure RRF candidate pool depth from `10` (ForensIQ's default coupled to `limit`) to `50` improves Recall@10, MRR, and Strong Recall@10 without modifying the fusion formula.
- **Heuristic Manglish fuzzy fallback adds noise:** Disabling `fuzzy_edit_distance` in `full_hybrid` improved graded nDCG@10 on this split, indicating that character-level Levenshtein matching (`threshold=0.72` over ASCII tokens ≥ 4 chars) promotes false-positive Latin words when IndicXlit is unavailable.
- **Exact vs semantic duplicates:** Exact SHA-256 matching (`find_evidence_by_hash`) accurately verifies byte-identical evidence without falsely collapsing near-duplicate analyst summaries (whose BGE-M3 cosine similarity reached `0.9132`).

## 14. Limitations

- **Pending human review:** Held-out test split results have **not** been executed because `qrels_v1.0.json` has `human_approved = false`. Development numbers must be treated as preliminary until human approval and held-out execution complete.
- **Synthetic corpus:** 100 synthetic documents (single chunk each under 900 chars) do not capture multi-page PDF OCR noise, real email thread structure, or large-scale latency effects.
- **Unavailable optional models:** IndicXlit (`ai4bharat-transliteration`/`fairseq`) and `multilingual-e5-large` weights are absent locally.
- **Unsupported capabilities:** Category/language/date/evidence-ID filters, automated semantic near-duplicate detection, and automated contradiction detection are not implemented in ForensIQ.
- **Candidate depth coupling:** `search_hybrid` truncates branch retrieval to `limit` before RRF fusion.

## 15. Reproducibility Instructions

```powershell
# 1. Regenerate frozen benchmark v1.0 (only if not yet frozen)
.venv\Scripts\python.exe scripts\prepare_retrieval_research_benchmark.py

# 2. Run development split benchmark (offline, isolated DB/index)
$env:KMP_DUPLICATE_LIB_OK='TRUE'
$env:HF_HUB_OFFLINE='1'
$env:TRANSFORMERS_OFFLINE='1'
.venv\Scripts\python.exe scripts\evaluate_retrieval_dataset.py --split development

# 3. Generate charts and report from development results
.venv\Scripts\python.exe scripts\generate_research_report.py --split development

# 4. AFTER independent human review sets human_approved=true in qrels_v1.0.json:
.venv\Scripts\python.exe scripts\evaluate_retrieval_dataset.py --split test
.venv\Scripts\python.exe scripts\generate_research_report.py --split test

# 5. Run automated tests
.venv\Scripts\python.exe -m pytest -s -q
```

## 16. Conclusion

This evaluation package audits the real ForensIQ retrieval stack, establishes a frozen, leak-free 100-document synthetic benchmark (`v1.0`) reusing valid manual corpus artifacts, delivers measured development-split comparisons across BM25, BGE-M3, Hybrid RRF, and full `search_hybrid`, verifies provenance and case-isolation guarantees, and enforces an automated human-approval gate before the held-out test split is unlocked for final publication numbers.
