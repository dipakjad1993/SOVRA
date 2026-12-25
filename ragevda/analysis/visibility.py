"""C-suite Visibility Score (Semrush-style, auditable).

Translates 0-1 cosine proximity + mention/citation evidence into executive
metrics:

* **Visibility 0-100** per entity: ``100 * (w_p * mean_proximity +
  w_m * mention_share_norm)`` where the weights come from
  ``config.visibility_weights`` (default 0.7 / 0.3, validated to sum to 1.0)
  and ``mention_share_norm`` is the entity's mention share divided by the
  LOUDEST entity's share  -  so the ceiling is 1.0 for the leader regardless of
  how many competitors are in the audit. The old ``share * len(entities)``
  clamp moved the ceiling with competitor count and made two audits of the
  same brand incomparable; it is gone.
* **Three SoV ledgers** (2026 answer-surface reality  -  ChatGPT ships ~27.3%
  of answers with zero citations, AIO only 0.7%, so a citation-only score is
  blind in the biggest room; BuzzStream 2026: only 23.1% of brand mentions
  carry a domain citation):
  - ``mention_sov_pct``  -  share of corpus docs mentioning the entity
  - ``citation_sov_pct``  -  share of high-relevance docs mentioning it
    (the "retrieval-room" ledger)
  - ``linked_sov_pct``  -  share of linked-anchor docs (the click-capable
    ledger)
* **Position**: rank of entity by visibility (1 = leader).
* **Competitor median delta**: brand visibility minus median competitor
  visibility (positive = beating the median, like Semrush AI Visibility
  Score vs median).
* **Evidence envelope**: every row carries ``derived_from`` naming the
  upstream metrics (proximity rows, citation ledger) so downstream consumers
  can trace the number without re-running the audit.

All inputs are REAL report evidence (proximity rows, citation ledger).
No synthesis.
"""
from __future__ import annotations

import statistics
from typing import Dict, List

DEFAULT_WEIGHTS = {"proximity": 0.7, "mention_share": 0.3}


def _resolve_weights(config) -> Dict[str, float]:
    """Read visibility_weights from config; fall back to 0.7/0.3; renormalise
    if a caller supplies a non-unit sum (never silently emit a >100 score)."""
    raw = getattr(config, "visibility_weights", None) or DEFAULT_WEIGHTS
    try:
        w_p = float(raw.get("proximity", DEFAULT_WEIGHTS["proximity"]))
        w_m = float(raw.get("mention_share", DEFAULT_WEIGHTS["mention_share"]))
    except (AttributeError, TypeError, ValueError):
        w_p, w_m = DEFAULT_WEIGHTS["proximity"], DEFAULT_WEIGHTS["mention_share"]
    if w_p < 0 or w_m < 0:
        w_p, w_m = DEFAULT_WEIGHTS["proximity"], DEFAULT_WEIGHTS["mention_share"]
    total = w_p + w_m
    if total <= 0:
        w_p, w_m = DEFAULT_WEIGHTS["proximity"], DEFAULT_WEIGHTS["mention_share"]
        total = w_p + w_m
    return {"proximity": round(w_p / total, 4), "mention_share": round(w_m / total, 4)}


def _norm_share(value: int, max_value: int) -> float:
    """Leader-normalised share in 0..1. Zero-safe; never divides by zero."""
    if max_value <= 0:
        return 0.0
    return min(1.0, float(value) / float(max_value))


def compute_visibility(report: Dict, config) -> Dict:
    prox_rows: List[Dict] = (report.get("proximity", {}) or {}).get("rows", []) or []
    cit = report.get("citation_gap", {}) or {}
    citations: List[Dict] = cit.get("citations", []) or []
    entity_summary: List[Dict] = cit.get("entity_summary", []) or []

    brand = config.target_brand
    entities = [brand] + list(config.competitor_entities or [])
    weights = _resolve_weights(config)
    w_p, w_m = weights["proximity"], weights["mention_share"]

    # per-entity mean proximity across topics
    prox_by_ent: Dict[str, List[float]] = {e: [] for e in entities}
    for r in prox_rows:
        e = r.get("entity", "")
        if e in prox_by_ent:
            try:
                prox_by_ent[e].append(float(r.get("proximity", 0) or 0))
            except (TypeError, ValueError):
                pass

    # mentions from proximity rows (fallback)  -  citation ledger is preferred
    mentions = {e: 0 for e in entities}
    for r in prox_rows:
        e = r.get("entity", "")
        if e in mentions:
            try:
                mentions[e] += int(r.get("mentions", 0) or 0)
            except (TypeError, ValueError):
                pass

    # citation-ledger ledgers (per-entity doc counts)
    cit_docs = {e: 0 for e in entities}
    linked_docs = {e: 0 for e in entities}
    high_rel_cit_docs = {e: 0 for e in entities}
    for row in entity_summary:
        e = row.get("entity", "")
        if e not in cit_docs:
            continue
        try:
            cit_docs[e] = int(row.get("docs_mentioned", 0) or 0)
            linked_docs[e] = int(row.get("docs_linked", 0) or 0)
        except (TypeError, ValueError):
            pass
    for c in citations:
        for e in entities:
            el = e.lower()
            present = el not in {str(x).lower() for x in (c.get("omitted") or [])}
            if not present:
                continue
            try:
                sim = float(c.get("max_topic_sim", 0) or 0)
            except (TypeError, ValueError):
                sim = 0.0
            # high-relevance room uses the same calibrated thresholds the
            # invisibility engine applies (fall back to config default)
            if sim >= float(getattr(config, "high_relevance_threshold", 0.70)):
                high_rel_cit_docs[e] += 1

    # Leader-normalised shares (ceiling fixed at 1.0 for the leader)
    max_mentions = max(mentions.values()) if mentions else 0
    max_cit = max(cit_docs.values()) if cit_docs else 0
    max_linked = max(linked_docs.values()) if linked_docs else 0

    total_mentions = sum(mentions.values()) or 1

    table = []
    for e in entities:
        mean_prox = (sum(prox_by_ent[e]) / len(prox_by_ent[e])) if prox_by_ent[e] else 0.0
        raw_share = mentions[e] / total_mentions
        share_norm = _norm_share(mentions[e], max_mentions)
        visibility = round(100.0 * (w_p * mean_prox + w_m * share_norm), 1)
        mention_sov = round(100.0 * raw_share, 2)
        citation_sov = round(100.0 * _norm_share(cit_docs[e], max_cit), 2)
        linked_sov = round(100.0 * _norm_share(linked_docs[e], max_linked), 2)
        table.append({
            "entity": e,
            "visibility": visibility,
            "mean_proximity": round(mean_prox, 4),
            "mentions": mentions[e],
            "citations_linked": linked_docs[e],
            "citations_unlinked": max(0, mentions[e] - linked_docs[e]),
            "mention_share_pct": round(100.0 * raw_share, 1),
            "mention_share_norm": round(share_norm, 4),
            "high_relevance_citation_docs": high_rel_cit_docs.get(e, 0),
            "sov_ledgers": {
                "mention_sov_pct": mention_sov,
                "citation_sov_pct": citation_sov,
                "linked_sov_pct": linked_sov,
            },
            "derived_from": [
                "proximity.rows(mean_proximity)",
                "citation_gap.entity_summary(docs_mentioned,docs_linked)",
                "citation_gap.citations(max_topic_sim>=high_relevance_threshold)",
            ],
        })
    table.sort(key=lambda r: r["visibility"], reverse=True)
    for i, r in enumerate(table):
        r["position"] = i + 1
    comp_vis = [r["visibility"] for r in table if r["entity"] != brand]
    median_comp = round(statistics.median(comp_vis), 1) if comp_vis else 0.0
    brand_row = next((r for r in table if r["entity"] == brand), None)
    delta = round((brand_row["visibility"] - median_comp), 1) if brand_row else 0.0
    return {
        "table": table,
        "brand_visibility": brand_row["visibility"] if brand_row else 0.0,
        "brand_position": brand_row["position"] if brand_row else None,
        "competitor_median_visibility": median_comp,
        "delta_vs_median": delta,
        "weights_used": weights,
        "share_normalisation": "entity mentions / loudest-entity mentions (leader = 1.0); "
                               "ceiling independent of competitor count",
        "sov_ledger_note": (
            "2026 answer surfaces split three ways: ChatGPT ships ~27.3% of "
            "answers with zero citations vs 0.7% for AIO (DataForSEO, 27.5M "
            "answers, Dec 2026) and only 23.1% of brand mentions carry a "
            "domain citation (BuzzStream, 12k responses, Jun 2026). "
            "mention/citation/linked ledgers are reported separately; "
            "visibility blends proximity + leader-normalised mention share."
        ),
        "method": (
            f"visibility=100*({w_p}*mean_proximity+{w_m}*mention_share_norm); "
            f"weights=config.visibility_weights (sum renormalised to 1.0); "
            f"share_norm=mentions/max(entity mentions); position=rank; "
            f"citations_linked from citation ledger; "
            f"delta=brand-competitor_median (Semrush-style)"
        ),
    }
