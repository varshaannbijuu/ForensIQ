"""Reproducible ranking metrics; accepts judged chunk IDs and ranked result IDs."""

from __future__ import annotations

from math import log2
from typing import Iterable


def query_metrics(ranked_ids: Iterable[str], relevant: set[str], *, exact_identifier: bool = False, k: int = 10) -> dict[str, float]:
    ranked = list(ranked_ids)
    if k < 1:
        raise ValueError("k must be positive")
    if not relevant:
        return {"recall_at_5": 0.0, "recall_at_10": 0.0, "mrr": 0.0, "ndcg_at_10": 0.0, "identifier_recall_at_1": 0.0 if exact_identifier else 0.0}
    hit_ranks = [index for index, chunk_id in enumerate(ranked, 1) if chunk_id in relevant]
    recall5 = len(set(ranked[:5]) & relevant) / len(relevant)
    recall10 = len(set(ranked[:10]) & relevant) / len(relevant)
    reciprocal_rank = 1.0 / hit_ranks[0] if hit_ranks else 0.0
    dcg = sum(1.0 / log2(rank + 1) for rank, chunk_id in enumerate(ranked[:10], 1) if chunk_id in relevant)
    ideal = sum(1.0 / log2(rank + 1) for rank in range(1, min(len(relevant), 10) + 1))
    return {
        "recall_at_5": recall5,
        "recall_at_10": recall10,
        "mrr": reciprocal_rank,
        "ndcg_at_10": dcg / ideal if ideal else 0.0,
        "identifier_recall_at_1": float(exact_identifier and bool(ranked) and ranked[0] in relevant),
    }


def aggregate_metrics(rows: list[dict[str, float]]) -> dict[str, float]:
    """Macro-average per-query metrics; empty runs return zeros."""
    if not rows:
        return {key: 0.0 for key in ("recall_at_5", "recall_at_10", "mrr", "ndcg_at_10", "identifier_recall_at_1")}
    keys = rows[0]
    return {key: sum(row[key] for row in rows) / len(rows) for key in keys}
