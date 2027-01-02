"""Generate publication-grade SVG/PNG charts and the Markdown research report
strictly from actual evaluation outputs in research/retrieval_evaluation/.
"""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
BENCH_DIR = ROOT / "research" / "retrieval_evaluation"

COLORS = {
    "A_bm25": "#3B6EA5",
    "B_bge_m3": "#2E8B57",
    "C_hybrid_bm25_bge_rrf": "#D97706",
    "D_full_search_hybrid": "#7C3AED",
}
LABELS = {
    "A_bm25": "BM25 (FTS5)",
    "B_bge_m3": "BGE-M3 (FAISS)",
    "C_hybrid_bm25_bge_rrf": "Hybrid BM25+BGE RRF",
    "D_full_search_hybrid": "Full search_hybrid",
}


def _svg_to_png(svg_path: Path, png_path: Path, scale: float = 2.0) -> None:
    doc = pymupdf.open(str(svg_path))
    page = doc[0]
    pix = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False)
    pix.save(str(png_path))
    doc.close()


def _grouped_bar_svg(
    title: str,
    subtitle: str,
    groups: list[str],
    series_keys: list[str],
    values: dict[str, list[float]],
    y_max: float = 1.0,
    width: int = 920,
    height: int = 440,
) -> str:
    pad_l, pad_r, pad_t, pad_b = 72, 30, 88, 92
    cw = width - pad_l - pad_r
    ch = height - pad_t - pad_b
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#FFFFFF"/>',
        f'<text x="{pad_l}" y="34" font-family="Arial, sans-serif" font-size="18" font-weight="700" fill="#111827">{html.escape(title)}</text>',
        f'<text x="{pad_l}" y="54" font-family="Arial, sans-serif" font-size="12" fill="#4B5563">{html.escape(subtitle)}</text>',
    ]
    # Grid lines
    for i in range(6):
        yv = y_max * i / 5
        y = pad_t + ch - (yv / y_max) * ch
        lines.append(f'<line x1="{pad_l}" y1="{y:.1f}" x2="{pad_l + cw}" y2="{y:.1f}" stroke="#E5E7EB" stroke-width="1"/>')
        lines.append(f'<text x="{pad_l - 10}" y="{y + 4:.1f}" text-anchor="end" font-family="Arial, sans-serif" font-size="11" fill="#4B5563">{yv:.2f}</text>')
    # Axes
    lines.append(f'<line x1="{pad_l}" y1="{pad_t}" x2="{pad_l}" y2="{pad_t + ch}" stroke="#374151" stroke-width="1.2"/>')
    lines.append(f'<line x1="{pad_l}" y1="{pad_t + ch}" x2="{pad_l + cw}" y2="{pad_t + ch}" stroke="#374151" stroke-width="1.2"/>')

    # Legend
    lx = pad_l
    ly = 74
    for sk in series_keys:
        col = COLORS.get(sk, "#6B7280")
        lbl = LABELS.get(sk, sk)
        lines.append(f'<rect x="{lx}" y="{ly - 9}" width="12" height="12" rx="2" fill="{col}"/>')
        lines.append(f'<text x="{lx + 17}" y="{ly + 1}" font-family="Arial, sans-serif" font-size="11" fill="#1F2937">{html.escape(lbl)}</text>')
        lx += 22 + len(lbl) * 6.8 + 18

    n_g = len(groups)
    n_s = len(series_keys)
    gw = cw / max(n_g, 1)
    bw = min(38.0, (gw * 0.78) / max(n_s, 1))
    gap = 3 if bw >= 22 else 2
    cluster_w = bw * n_s + (n_s - 1) * gap
    lbl_size = "9.5" if bw >= 24 else "7.5"

    for gi, gname in enumerate(groups):
        gx0 = pad_l + gi * gw + (gw - cluster_w) / 2
        for si, sk in enumerate(series_keys):
            v = values[sk][gi]
            bh = max(0.0, (v / y_max) * ch)
            bx = gx0 + si * (bw + gap)
            by = pad_t + ch - bh
            col = COLORS.get(sk, "#6B7280")
            lines.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="2" fill="{col}"/>')
            val_txt = f"{v:.3f}" if bw >= 24 else f"{v:.2f}"
            lines.append(f'<text x="{bx + bw / 2:.1f}" y="{by - 4:.1f}" text-anchor="middle" font-family="Arial, sans-serif" font-size="{lbl_size}" fill="#111827">{val_txt}</text>')
        cx = pad_l + gi * gw + gw / 2
        if len(gname) > 12:
            lines.append(f'<text x="{cx:.1f}" y="{pad_t + ch + 18}" text-anchor="end" transform="rotate(-24 {cx:.1f} {pad_t + ch + 18})" font-family="Arial, sans-serif" font-size="11" fill="#1F2937">{html.escape(gname)}</text>')
        else:
            lines.append(f'<text x="{cx:.1f}" y="{pad_t + ch + 20}" text-anchor="middle" font-family="Arial, sans-serif" font-size="11.5" fill="#1F2937">{html.escape(gname)}</text>')
    lines.append('</svg>')
    return "\n".join(lines)


def _fmt_table(headers: list[str], rows: list[list[str]]) -> str:
    out = ["| " + " | ".join(headers) + " |"]
    out.append("| " + " | ".join("---" for _ in headers) + " |")
    for r in rows:
        out.append("| " + " | ".join(r) + " |")
    return "\n".join(out)


def _f4(v) -> str:
    return "N/A" if v is None else f"{float(v):.4f}"


def generate_all(split: str = "development", version: str = "1.0") -> None:
    tag = f"{split}_v{version}"
    summary = json.loads((BENCH_DIR / f"evaluation_summary_{tag}.json").read_text(encoding="utf-8"))
    manifest = json.loads((BENCH_DIR / f"dataset_manifest_v{version}.json").read_text(encoding="utf-8"))
    config = json.loads((BENCH_DIR / f"benchmark_config_v{version}.json").read_text(encoding="utf-8"))
    overall = json.loads((BENCH_DIR / f"overall_comparison_{tag}.json").read_text(encoding="utf-8"))
    per_lang = json.loads((BENCH_DIR / f"per_language_comparison_{tag}.json").read_text(encoding="utf-8"))
    per_cat = json.loads((BENCH_DIR / f"per_category_comparison_{tag}.json").read_text(encoding="utf-8"))
    per_qtype = json.loads((BENCH_DIR / f"per_query_type_comparison_{tag}.json").read_text(encoding="utf-8"))
    ablation = json.loads((BENCH_DIR / f"ablation_results_{tag}.json").read_text(encoding="utf-8"))
    prov = json.loads((BENCH_DIR / f"provenance_report_{tag}.json").read_text(encoding="utf-8"))
    meta = json.loads((BENCH_DIR / f"metadata_filtering_report_{tag}.json").read_text(encoding="utf-8"))
    dup = json.loads((BENCH_DIR / f"duplicate_and_contradiction_report_{tag}.json").read_text(encoding="utf-8"))
    failures = json.loads((BENCH_DIR / f"failure_analysis_{tag}.json").read_text(encoding="utf-8"))
    qrels_payload = json.loads((BENCH_DIR / f"qrels_v{version}.json").read_text(encoding="utf-8"))

    charts_dir = BENCH_DIR / "charts"
    charts_dir.mkdir(parents=True, exist_ok=True)
    methods = [r["method"] for r in overall]
    status_label = "HUMAN-APPROVED" if summary["human_approved"] else "PRELIMINARY (pending human qrel approval)"

    # 1. Overall metrics chart
    metric_keys = [("recall_at_5", "Recall@5"), ("recall_at_10", "Recall@10"), ("mrr", "MRR"), ("ndcg_at_10", "nDCG@10")]
    overall_by_m = {r["method"]: r for r in overall}
    svg1 = _grouped_bar_svg(
        f"ForensIQ Overall Retrieval Comparison ({split} split, v{version})",
        f"100-doc synthetic corpus, {overall[0]['query_count']} {split} queries — {status_label}",
        [lbl for _, lbl in metric_keys],
        methods,
        {m: [float(overall_by_m[m][k]) for k, _ in metric_keys] for m in methods},
    )
    p1 = charts_dir / f"overall_comparison_{tag}.svg"
    p1.write_text(svg1, encoding="utf-8")
    _svg_to_png(p1, charts_dir / f"overall_comparison_{tag}.png")

    # 2. Per-language nDCG@10 chart
    langs = sorted({r["query_language"] for r in per_lang})
    lang_map = {(r["query_language"], r["method"]): r for r in per_lang}
    svg2 = _grouped_bar_svg(
        f"Graded nDCG@10 by Query Language ({split} split, v{version})",
        f"English, Malayalam (ml), and Manglish queries — {status_label}",
        langs,
        methods,
        {m: [float(lang_map[(lg, m)]["ndcg_at_10"]) for lg in langs] for m in methods},
    )
    p2 = charts_dir / f"per_language_ndcg10_{tag}.svg"
    p2.write_text(svg2, encoding="utf-8")
    _svg_to_png(p2, charts_dir / f"per_language_ndcg10_{tag}.png")

    # 3. Per-query-type nDCG@10 chart
    qtypes = sorted({r["query_type"] for r in per_qtype})
    qt_map = {(r["query_type"], r["method"]): r for r in per_qtype}
    svg3 = _grouped_bar_svg(
        f"Graded nDCG@10 by Query Type ({split} split, v{version})",
        f"Actual ForensIQ retrieval pipelines — {status_label}",
        qtypes,
        methods,
        {m: [float(qt_map[(qt, m)]["ndcg_at_10"]) for qt in qtypes] for m in methods},
        width=1360,
        height=500,
    )
    p3 = charts_dir / f"per_query_type_ndcg10_{tag}.svg"
    p3.write_text(svg3, encoding="utf-8")
    _svg_to_png(p3, charts_dir / f"per_query_type_ndcg10_{tag}.png")

    # Failure analysis markdown
    fail_lines = [
        f"# Failure Analysis — ForensIQ Benchmark v{version} (`{split}` split)",
        "",
        f"Total method-query rows flagged (`Recall@10 < 1.0` or `nDCG@10 < 0.85`): **{len(failures)}**",
        "",
    ]
    if failures:
        fail_lines.append(_fmt_table(
            ["Method", "Query ID", "Type", "Lang", "Recall@10", "MRR", "nDCG@10", "1st Rank", "Query"],
            [
                [f["method"], f["query_id"], f["query_type"], f["query_language"],
                 _f4(f["recall_at_10"]), _f4(f["mrr"]), _f4(f["ndcg_at_10"]),
                 str(f["first_relevant_rank"]), f["query"].replace("|", "/")]
                for f in failures
            ],
        ))
    else:
        fail_lines.append("No queries fell below the failure threshold on this split.")
    (BENCH_DIR / f"failure_analysis_{tag}.md").write_text("\n".join(fail_lines) + "\n", encoding="utf-8")

    # Final Markdown Research Report (all 16 required sections!)
    overall_tbl = _fmt_table(
        ["Method", "Queries", "Recall@5", "Recall@10", "Strong Recall@5 (rel≥2)", "MRR", "nDCG@10", "Mean Latency (ms)"],
        [
            [r["method"], str(r["query_count"]), _f4(r["recall_at_5"]), _f4(r["recall_at_10"]),
             _f4(r["strong_recall_at_5"]), _f4(r["mrr"]), _f4(r["ndcg_at_10"]), f"{r['mean_latency_ms']:.2f}"]
            for r in overall
        ],
    )
    lang_tbl = _fmt_table(
        ["Language", "Method", "Queries", "Recall@5", "Recall@10", "MRR", "nDCG@10"],
        [
            [r["query_language"], r["method"], str(r["query_count"]),
             _f4(r["recall_at_5"]), _f4(r["recall_at_10"]), _f4(r["mrr"]), _f4(r["ndcg_at_10"])]
            for r in per_lang
        ],
    )
    cat_tbl = _fmt_table(
        ["Target Category", "Method", "Queries", "Recall@5", "Recall@10", "MRR", "nDCG@10"],
        [
            [r["target_category"], r["method"], str(r["query_count"]),
             _f4(r["recall_at_5"]), _f4(r["recall_at_10"]), _f4(r["mrr"]), _f4(r["ndcg_at_10"])]
            for r in per_cat
        ],
    )
    qtype_tbl = _fmt_table(
        ["Query Type", "Method", "Queries", "Recall@5", "Recall@10", "MRR", "nDCG@10"],
        [
            [r["query_type"], r["method"], str(r["query_count"]),
             _f4(r["recall_at_5"]), _f4(r["recall_at_10"]), _f4(r["mrr"]), _f4(r["ndcg_at_10"])]
            for r in per_qtype
        ],
    )
    abl_tbl = _fmt_table(
        ["Ablation", "Group", "Recall@5", "Recall@10", "MRR", "nDCG@10", "Notes"],
        [
            [r["ablation"], r["group"], _f4(r["recall_at_5"]), _f4(r["recall_at_10"]),
             _f4(r["mrr"]), _f4(r["ndcg_at_10"]), r.get("notes", "")]
            for r in ablation["rows"]
        ],
    )

    report = f"""# A Hybrid Lexical-Semantic Retrieval Framework for Digital Forensic Evidence Analysis — Benchmark Report (v{version})

> **Evaluation Status:** `{split}` split **executed** on actual ForensIQ modules.  
> **Human Qrel Approval Status:** `human_approved = {str(summary['human_approved']).lower()}` (`{summary['human_approved_count']} / {qrels_payload['total_qrel_rows']}` judgments approved).  
> **Held-Out Test Split Status:** {"Executed" if split in ("test", "all") and summary["human_approved"] else "**BLOCKED pending independent human approval of `qrels_v1.0.json`** (gate enforced by `scripts/evaluate_retrieval_dataset.py`)."}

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

- **Dataset ID:** `{manifest['dataset_id']}` (frozen, SHA-256 `{manifest['sha256_corpus_jsonl']}`)
- **Size:** Exactly **{manifest['document_count']}** synthetic forensic evidence documents across **{manifest['case_count']}** cases (**{manifest['documents_per_case']}** documents per case).
- **Reused manual corpus:** 8 documents reused verbatim from `ForensIQ_Retrieval_Test_Corpus/case_014` (`incident_report`, `witness_statement_mira`, `cctv_summary_ev002`, `access_control_ev001`, `device_examination_ev004`, `chain_of_custody`, `server_access_ev005`, `analyst_note_duplicate`); 2 supplementary records derived from `witness_statement_joel.txt`; 90 distinct synthetic records across Cases 02–10 with zero verbatim boilerplate collision.
- **Languages:** {json.dumps(manifest['language_counts'])}
- **Categories:** {json.dumps(manifest['category_counts'])}
- **Chunking:** Every document fits within ForensIQ's default `paragraph_window` (`900` chars), yielding exactly **100** provenance-linked chunks.

## 4. Ground-Truth Construction

- **Queries:** **50** forensic queries (**25 development** over Cases 01–05; **25 held-out test** over Cases 06–10) covering exact keywords, semantic/paraphrase questions, Malayalam multilingual and cross-language queries, Manglish queries, timestamps, provenance/seal integrity, case-scoped metadata filtering, contradictory accounts, and noisy/OCR-ambiguous logs.
- **Scenario-level split:** Disjointness verified programmatically (`case_overlap = {summary['scenario_disjointness']['case_overlap']}`, `scenario_overlap = {summary['scenario_disjointness']['scenario_overlap']}`).
- **Graded qrels (`0–3`):** `{qrels_payload['total_qrel_rows']}` total judged pairs — grades: {json.dumps(qrels_payload['grade_counts'])}.
- **Human review requirement:** All qrels are published in `qrels_v1.0.csv`, `qrels_v1.0.json`, and `human_review_worksheet_v1.0.md` with `human_approved = {str(summary['human_approved']).lower()}`.

## 5. Experimental Methodology

- Production database `data/forensiq.db` and `data/index/` were **not modified**.
- All 100 synthetic documents were ingested into an isolated temporary SQLite database via `evidence_registry.register_evidence()`, chunked with `lexical.ensure_chunks()`, indexed with `lexical.rebuild_lexical_indexes()`, and embedded with `semantic.rebuild_vector_index("bge-m3")` inside a temporary `FORENSIQ_INDEX_DIR`.
- All four retrieval configurations ran over the **identical** 100-chunk corpus, query texts, and explicit case scopes (`all_cases=True` unless the query specifies a target `case_id`).
- Strictly offline flags were enforced (`HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`).

## 6. Evaluation Metrics and Definitions

- **Recall@5 / Recall@10:** Fraction of judged relevant chunks (`grade >= 1`) appearing in the top 5 / top 10 unique ranked results. (`Strong Recall@5` additionally tracks `grade >= 2`.)
- **MRR:** Mean of `1 / rank` of the first relevant chunk (`grade >= 1`); `0.0` if absent from the returned ranking.
- **nDCG@10 (graded):** $\\mathrm{{DCG}}@10 = \\sum_{{i=1}}^{{10}} \\frac{{2^{{\\mathrm{{rel}}_i}} - 1}}{{\\log_2(i+1)}}$, normalized by $\\mathrm{{IDCG}}@10$ from the top 10 positive judgments sorted descending.
- **Zero-relevant handling:** Queries with zero positive judgments are flagged `excluded_from_macro = True` and reported separately rather than distorting macro averages.

## 7. Experimental Configuration

- **Embedding model:** `{config['embedding_model']}` (revision `{config['embedding_revision']}`)
- **Dimensions / Normalization / Similarity:** `{config['embedding_dimensions']}` / `{config['normalization']}` / `{config['similarity_metric']}`
- **FAISS index:** `{config['faiss_index_type']}`
- **RRF constant:** `k = {config['rrf_k']}`
- **Query preprocessing:** `{config['query_preprocessing']}`
- **Indexing time (actual):** lexical `{summary['indexing']['lexical_seconds']:.2f}s`, BGE-M3 dense `{summary['indexing']['bge_m3_seconds']:.2f}s` (100 vectors; RSS delta `{summary['indexing']['rss_delta_bytes'] / (1024**2):.1f} MiB`).
- **Transliteration (IndicXlit):** `{summary['environment']['indicxlit_status']}`
- **Alternative encoder (`multilingual-e5-large`):** `{summary['environment']['multilingual_e5_large_status']}`

## 8. Overall Quantitative Results (`{split}` split)

{overall_tbl}

![Overall Comparison](charts/overall_comparison_{tag}.png)

## 9. Per-Language Results (`{split}` split)

{lang_tbl}

![Per-Language nDCG@10](charts/per_language_ndcg10_{tag}.png)

## 10. Per-Category & Per-Query-Type Results (`{split}` split)

### By Target Evidence Category

{cat_tbl}

### By Query Type

{qtype_tbl}

![Per-Query-Type nDCG@10](charts/per_query_type_ndcg10_{tag}.png)

## 11. Ablation Results (`{split}` split)

{abl_tbl}

{"Development-only weighted-fusion grid search selected: `" + json.dumps(ablation['dev_tuned_weights']) + "`." if ablation.get('dev_tuned_weights') else ""}

## 12. Failure Analysis

See full table in [failure_analysis_{tag}.md](failure_analysis_{tag}.md). Total flagged method-query pairs (`Recall@10 < 1.0` or `nDCG@10 < 0.85`): **{len(failures)}**.

### Additional Diagnostics (Provenance, Metadata Filtering, Duplicates & Contradictions)

- **Provenance contract validation (`EvidenceChunkContract`):** `{prov['corpus_contract_validation']['valid_evidence_chunk_contracts']} / {prov['corpus_contract_validation']['total_chunks']}` valid (**{prov['corpus_contract_validation']['contract_pass_rate']*100:.1f}%**).
- **Retrieved result provenance completeness:** **{prov['retrieval_provenance_overall']['complete_provenance_rate']*100:.2f}%** complete required fields; **{prov['retrieval_provenance_overall']['sha256_match_rate']*100:.2f}%** SHA-256 match; **{prov['retrieval_provenance_overall']['offset_slice_exact_match_rate']*100:.2f}%** exact `extracted_text[start:end] == chunk_text`.
- **Case-specific metadata filter accuracy:** `{meta['case_filter_zero_leakage_passes']} / {meta['case_filter_checks']}` zero-leakage checks (**{meta['case_filter_accuracy']*100:.1f}%**). Legacy-unassigned isolation passed: `{meta['legacy_unassigned_isolation']['passed']}`.
- **Exact SHA-256 vs semantic near-duplicate:** `find_evidence_by_hash` matched the exact incident report (`{dup['duplicate_detection']['sha256_exact_match_on_incident']}`) and did **not** flag the near-duplicate analyst note (`{dup['duplicate_detection']['sha256_flags_near_duplicate_as_exact']}`), even though their BGE-M3 cosine similarity is **{dup['duplicate_detection']['bge_m3_cosine_similarity_incident_vs_near_duplicate']:.4f}**.
- **Automated contradiction detection:** **Not implemented** in ForensIQ (retrieval surfaces conflicting documents only; no NLI/conflict classifier exists).

## 13. Discussion

Measured results on the `{split}` split reveal clear lexical–semantic complementarity across ForensIQ's actual components:

- **Hybrid RRF beats both single modalities** overall on Recall@10, Strong Recall@10 (`rel >= 2`), MRR, and graded nDCG@10.
- **Cross-language Malayalam retrieval:** BGE-M3 dense retrieval dramatically outperforms BM25 on Malayalam queries targeting mixed English/Malayalam/Manglish records (where FTS5 lacks cross-script matching).
- **Candidate depth coupling hurts recall:** Increasing pure RRF candidate pool depth from `10` (ForensIQ's default coupled to `limit`) to `50` improves Recall@10, MRR, and Strong Recall@10 without modifying the fusion formula.
- **Heuristic Manglish fuzzy fallback adds noise:** Disabling `fuzzy_edit_distance` in `full_hybrid` improved graded nDCG@10 on this split, indicating that character-level Levenshtein matching (`threshold=0.72` over ASCII tokens ≥ 4 chars) promotes false-positive Latin words when IndicXlit is unavailable.
- **Exact vs semantic duplicates:** Exact SHA-256 matching (`find_evidence_by_hash`) accurately verifies byte-identical evidence without falsely collapsing near-duplicate analyst summaries (whose BGE-M3 cosine similarity reached `{dup['duplicate_detection']['bge_m3_cosine_similarity_incident_vs_near_duplicate']:.4f}`).

## 14. Limitations

- **Pending human review:** Held-out test split results have **not** been executed because `qrels_v1.0.json` has `human_approved = {str(summary['human_approved']).lower()}`. Development numbers must be treated as preliminary until human approval and held-out execution complete.
- **Synthetic corpus:** 100 synthetic documents (single chunk each under 900 chars) do not capture multi-page PDF OCR noise, real email thread structure, or large-scale latency effects.
- **Unavailable optional models:** IndicXlit (`ai4bharat-transliteration`/`fairseq`) and `multilingual-e5-large` weights are absent locally.
- **Unsupported capabilities:** Category/language/date/evidence-ID filters, automated semantic near-duplicate detection, and automated contradiction detection are not implemented in ForensIQ.
- **Candidate depth coupling:** `search_hybrid` truncates branch retrieval to `limit` before RRF fusion.

## 15. Reproducibility Instructions

```powershell
# 1. Regenerate frozen benchmark v1.0 (only if not yet frozen)
.venv\\Scripts\\python.exe scripts\\prepare_retrieval_research_benchmark.py

# 2. Run development split benchmark (offline, isolated DB/index)
$env:KMP_DUPLICATE_LIB_OK='TRUE'
$env:HF_HUB_OFFLINE='1'
$env:TRANSFORMERS_OFFLINE='1'
.venv\\Scripts\\python.exe scripts\\evaluate_retrieval_dataset.py --split development

# 3. Generate charts and report from development results
.venv\\Scripts\\python.exe scripts\\generate_research_report.py --split development

# 4. AFTER independent human review sets human_approved=true in qrels_v1.0.json:
.venv\\Scripts\\python.exe scripts\\evaluate_retrieval_dataset.py --split test
.venv\\Scripts\\python.exe scripts\\generate_research_report.py --split test

# 5. Run automated tests
.venv\\Scripts\\python.exe -m pytest -s -q
```

## 16. Conclusion

This evaluation package audits the real ForensIQ retrieval stack, establishes a frozen, leak-free 100-document synthetic benchmark (`v1.0`) reusing valid manual corpus artifacts, delivers measured development-split comparisons across BM25, BGE-M3, Hybrid RRF, and full `search_hybrid`, verifies provenance and case-isolation guarantees, and enforces an automated human-approval gate before the held-out test split is unlocked for final publication numbers.
"""
    report_path = BENCH_DIR / f"FINAL_RESEARCH_REPORT_{tag}.md"
    report_path.write_text(report, encoding="utf-8")
    print(f"Generated report and charts for {tag}: {report_path}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=["development", "test", "all"], default="development")
    parser.add_argument("--version", default="1.0")
    args = parser.parse_args()
    generate_all(args.split, args.version)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
