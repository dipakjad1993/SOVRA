"""Signal ROI Ledger  -  evidence-graded levers joined to this run's metrics.

Why: operators are sold tactics with wildly different empirical support. The
2026 correlation evidence (Ahrefs Brand Radar, 75,000 brands, published
3 Sept 2026  -  308.3M monthly AIO prompts + Gemini/Perplexity/ChatGPT/Copilot/
AI Mode panels) shows YouTube mentions at r=0.737 and raw backlinks at ~0.
This module joins that static, sourced evidence table to the numbers THIS run
actually measured, so the recommendation list can say which lever the data
supports and which the agency pitch is selling.

Correlation is NOT causation  -  every row carries the study source and an
explicit caveat. Nothing here is synthesised: the "your value" column is read
from real report evidence (citation ledger, harvested corpus, UGC presence).
"""
from __future__ import annotations

from typing import Dict, List

from ..utils import get_logger

logger = get_logger("ragevda.analysis.signal_roi")

# Static, sourced evidence table (2026). r = Spearman/Pearson correlation with
# AI brand visibility as published; range = across engines where reported.
SIGNAL_EVIDENCE = [
    {
        "signal": "youtube_mentions",
        "label": "YouTube mentions of the brand",
        "correlation": 0.737,
        "correlation_range": "0.737 (strongest single predictor)",
        "source": "Ahrefs Brand Radar (75,000 brands), 3 Sep 2026",
        "lever_class": "earned_media",
        "verdict_if_low": "PRIORITY  -  strongest measured predictor; publish video, earn mentions",
    },
    {
        "signal": "youtube_view_counts",
        "label": "YouTube view counts (watched, not just published)",
        "correlation": 0.717,
        "correlation_range": "0.717",
        "source": "Ahrefs Brand Radar, 3 Sep 2026",
        "lever_class": "earned_media",
        "verdict_if_low": "PRIORITY  -  distribution matters more than publishing",
    },
    {
        "signal": "web_brand_mentions",
        "label": "Web brand mentions (linked OR unlinked)",
        "correlation": 0.68,
        "correlation_range": "0.656-0.709 across ChatGPT/AI Mode/AIO",
        "source": "Ahrefs Brand Radar, 3 Sep 2026",
        "lever_class": "digital_pr",
        "verdict_if_low": "PRIORITY  -  unlinked coverage counts; pitch roundups, podcasts, newsletters",
    },
    {
        "signal": "unlinked_mentions",
        "label": "Unlinked brand mentions specifically",
        "correlation": 0.664,
        "correlation_range": "0.664 (AIO) vs 0.218 backlinks",
        "source": "Ahrefs AI Overview Brand Visibility Factors, Apr 2026",
        "lever_class": "digital_pr",
        "verdict_if_low": "PRIORITY  -  the classic hierarchy inverts: mention > link",
    },
    {
        "signal": "anchor_text_links",
        "label": "Anchor-text links",
        "correlation": 0.57,
        "correlation_range": "0.511-0.628",
        "source": "Ahrefs Brand Radar, 3 Sep 2026",
        "lever_class": "link_building",
        "verdict_if_low": "SECONDARY  -  still positive but weaker than unlinked mentions",
    },
    {
        "signal": "domain_rating",
        "label": "Domain Rating / authority",
        "correlation": 0.30,
        "correlation_range": "0.266-0.326",
        "source": "Ahrefs Brand Radar, 3 Sep 2026",
        "lever_class": "link_building",
        "verdict_if_low": "DEPRIORITISE as a GEO lever  -  sharp demotion from traditional SEO",
    },
    {
        "signal": "raw_backlinks",
        "label": "Raw backlink / page-count volume",
        "correlation": 0.0,
        "correlation_range": "~0 (no meaningful relationship)",
        "source": "Ahrefs Brand Radar, 3 Sep 2026",
        "lever_class": "link_building",
        "verdict_if_low": "STOP  -  buying volume does not move AI visibility",
    },
    {
        "signal": "ad_spend",
        "label": "Paid ad spend",
        "correlation": 0.25,
        "correlation_range": "0.215-0.286",
        "source": "Ahrefs Brand Radar, 3 Sep 2026",
        "lever_class": "paid",
        "verdict_if_low": "CONTEXT ONLY  -  paid media does not buy AI recommendation",
    },
]


def _domain_count(docs, needle: str) -> int:
    needle = (needle or "").lower()
    if not needle:
        return 0
    n = 0
    for d in docs or []:
        dom = (getattr(d, "domain", "") or "").lower()
        url = (getattr(d, "url", "") or "").lower()
        if needle in dom or needle in url:
            n += 1
    return n


def _mention_count(entity_summary: List[Dict], entity: str, field: str) -> int:
    for row in entity_summary or []:
        if str(row.get("entity", "")).lower() == str(entity or "").lower():
            try:
                return int(row.get(field, 0) or 0)
            except (TypeError, ValueError):
                return 0
    return 0


def signal_roi_report(report: Dict, config, docs=None) -> Dict:
    """Join the sourced correlation table to this run's measured values.

    ``docs`` defaults to the provenance list; pass live Documents when
    available so YouTube presence is measured from the real corpus.
    """
    cit = (report or {}).get("citation_gap", {}) or {}
    entity_summary = cit.get("entity_summary", []) or []
    brand = getattr(config, "target_brand", "") or ""
    docs = docs if docs is not None else []

    youtube_docs = _domain_count(docs, "youtube.com") + _domain_count(docs, "youtu.be")
    brand_mentions = _mention_count(entity_summary, brand, "docs_mentioned")
    brand_linked = _mention_count(entity_summary, brand, "docs_linked")
    brand_unlinked = max(0, brand_mentions - brand_linked)
    total_docs = 1
    for row in entity_summary:
        try:
            total_docs = max(total_docs, int(row.get("docs_total", 0) or 0))
        except (TypeError, ValueError):
            pass

    measured = {
        "youtube_mentions": {
            "your_value": youtube_docs,
            "unit": "harvested YouTube docs in corpus",
            "measured": youtube_docs > 0,
        },
        "youtube_view_counts": {
            "your_value": None,
            "unit": "not observable from a local corpus",
            "measured": False,
            "note": "view counts require platform APIs; tracked qualitatively only",
        },
        "web_brand_mentions": {
            "your_value": brand_mentions,
            "unit": f"corpus docs mentioning brand (of {total_docs})",
            "measured": brand_mentions > 0,
        },
        "unlinked_mentions": {
            "your_value": brand_unlinked,
            "unit": "corpus docs mentioning brand without anchor link",
            "measured": brand_mentions > 0,
        },
        "anchor_text_links": {
            "your_value": brand_linked,
            "unit": "corpus docs linking brand as anchor",
            "measured": brand_mentions > 0,
        },
        "domain_rating": {
            "your_value": None,
            "unit": "third-party metric (not fetched  -  no API keys)",
            "measured": False,
        },
        "raw_backlinks": {
            "your_value": brand_linked,
            "unit": "proxy: linked docs in harvested corpus",
            "measured": brand_mentions > 0,
        },
        "ad_spend": {
            "your_value": None,
            "unit": "not observable locally",
            "measured": False,
        },
    }

    rows: List[Dict] = []
    for ev in SIGNAL_EVIDENCE:
        m = measured.get(ev["signal"], {})
        value = m.get("your_value")
        if ev["signal"] in ("youtube_mentions", "youtube_view_counts") and (value or 0) == 0:
            verdict = ev["verdict_if_low"]
        elif ev["signal"] in ("web_brand_mentions", "unlinked_mentions") and (value or 0) < max(3, total_docs // 20):
            verdict = ev["verdict_if_low"]
        elif ev["signal"] == "raw_backlinks":
            verdict = "REFERENCE ONLY  -  correlation ~0; do not pitch volume"
        elif ev["signal"] == "ad_spend":
            verdict = "REFERENCE ONLY  -  r<=0.29; paid does not buy recommendation"
        else:
            verdict = "SUSTAIN  -  evidence-supported, keep investing"
        rows.append({
            **ev,
            "your_value": value,
            "your_unit": m.get("unit", ""),
            "measured": bool(m.get("measured", False)),
            "verdict": verdict,
            "note": m.get("note"),
        })

    rows.sort(key=lambda r: (r["correlation"]), reverse=True)
    return {
        "rows": rows,
        "brand": brand,
        "evidence_base": {
            "study": "Ahrefs Brand Radar",
            "brands": 75000,
            "published": "2026-09-03",
            "panels": ["Google AI Overviews (308.3M monthly prompts)", "Gemini (31.5M)",
                       "Perplexity (31.4M)", "ChatGPT (31.3M)", "Copilot (30.9M)",
                       "Google AI Mode (29.4M)"],
            "caveat": "Correlation is not causation. Established brands receive more "
                      "mentions, links and visibility simultaneously. Treat as "
                      "evidence-graded prioritisation, not a causal ranking factor.",
        },
        "method": ("static sourced correlation table joined to live run metrics "
                   "(citation ledger doc counts + harvested YouTube presence); "
                   "unmeasurable signals are marked measured=false, never faked"),
    }


def top_levers(roi: Dict, n: int = 3) -> List[Dict]:
    """Highest-correlation rows where the run measured a real gap."""
    out = []
    for r in (roi or {}).get("rows", []) or []:
        if not r.get("measured"):
            continue
        if str(r.get("verdict", "")).startswith(("PRIORITY", "STOP", "DEPRIORITISE")):
            out.append(r)
        if len(out) >= n:
            break
    if not out:
        out = [r for r in (roi or {}).get("rows", []) or [] if r.get("measured")][:n]
    return out
