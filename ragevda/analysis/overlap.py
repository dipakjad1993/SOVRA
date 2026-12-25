"""Per-engine source-overlap matrix (the "one playbook doesn't fit all" proof).

2026 evidence: URL-level Jaccard similarity between organic Google, AI
Overviews and Gemini citations runs 0.11-0.18 across 11,500 queries
(Grossman et al. 2026, via the arXiv GEO critical survey), and 53% of
AIO-cited domains do not appear in the organic top-10 (27% outside top-100).
Visibility is therefore indexed BY ENGINE AND SURFACE  -  a site can rank #1
organically and be absent from AIO.

This module computes the same style of overlap grid from THIS run's real
harvest:

* ``organic_domains``  -  domains of the harvested organic corpus.
* per-engine ``cited_domains``  -  domains from ``metadata.cited_urls`` on
  answer-harvester documents (requires answer_harvester != off).
* Jaccard(A, B) = |A∩B| / |A∪B| for organicxengine and enginexengine.
* ``outside_corpus_pct``  -  share of an engine's cited domains never seen in
  the harvested corpus (proxy for "outside the organic set we measured").

Fail-open: with no answer samples the block reports ``configured: false``
with the reason (triage, not tracking)  -  never a fabricated grid.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Set
from urllib.parse import urlparse

from ..utils import get_logger

logger = get_logger("ragevda.analysis.overlap")


def _domain(url: str) -> str:
    try:
        host = urlparse(url or "").netloc.lower()
    except Exception:  # noqa: BLE001
        return ""
    return host[4:] if host.startswith("www.") else host


def _jaccard(a: Set[str], b: Set[str]) -> Optional[float]:
    if not a and not b:
        return None
    union = a | b
    if not union:
        return None
    return round(len(a & b) / len(union), 4)


def overlap_matrix(docs, engine_matrix: Optional[List[str]] = None,
                   organic_docs=None) -> Dict:
    """Build the organic x engine and engine x engine Jaccard grid."""
    all_docs = list(docs or [])
    organic = [d for d in all_docs
               if (getattr(d, "source_type", "") or "") != "answer"]
    answers = [d for d in all_docs
               if (getattr(d, "source_type", "") or "") == "answer"]

    organic_domains: Set[str] = {
        dom for dom in (_domain(getattr(d, "url", "")) for d in organic) if dom}

    # engine -> cited domains (from real cited_urls metadata)
    cited_by_engine: Dict[str, Set[str]] = {}
    answer_count = 0
    for d in answers:
        md = getattr(d, "metadata", {}) or {}
        engine = str(md.get("engine", "") or "unknown")
        cited = md.get("cited_urls") or []
        answer_count += 1
        bucket = cited_by_engine.setdefault(engine, set())
        for u in cited:
            dom = _domain(str(u))
            if dom:
                bucket.add(dom)

    if not answers or not cited_by_engine:
        return {
            "configured": False,
            "reason": ("no answer-harvester samples in this run  -  set "
                       "answer_harvester: multi with BRAVE/TAVILY/EXA keys to "
                       "measure live engine citations (triage only without them)"),
            "organic_domain_count": len(organic_domains),
            "engine_matrix": list(engine_matrix or []),
            "method": "requires source_type=answer docs with metadata.cited_urls",
        }

    engines = sorted(cited_by_engine.keys())
    if engine_matrix:
        # keep configured order first, then any extra engines seen live
        ordered = [e for e in engine_matrix if e in cited_by_engine]
        ordered += [e for e in engines if e not in ordered]
        engines = ordered

    organic_x_engine = []
    for e in engines:
        cited = cited_by_engine[e]
        jac = _jaccard(organic_domains, cited)
        outside = (len(cited - organic_domains) / len(cited) * 100.0) if cited else 0.0
        organic_x_engine.append({
            "engine": e,
            "jaccard_vs_organic": jac,
            "cited_domains": len(cited),
            "shared_with_organic": len(cited & organic_domains),
            "outside_harvested_corpus_pct": round(outside, 1),
            "answer_samples": sum(
                1 for d in answers
                if str((getattr(d, "metadata", {}) or {}).get("engine", "")) == e),
        })

    engine_x_engine = []
    for i, a in enumerate(engines):
        for b in engines[i + 1:]:
            engine_x_engine.append({
                "engine_a": a, "engine_b": b,
                "jaccard": _jaccard(cited_by_engine[a], cited_by_engine[b]),
                "shared_domains": len(cited_by_engine[a] & cited_by_engine[b]),
            })

    jaccards = [r["jaccard_vs_organic"] for r in organic_x_engine
                if r["jaccard_vs_organic"] is not None]
    return {
        "configured": True,
        "organic_domain_count": len(organic_domains),
        "answer_samples": answer_count,
        "organic_x_engine": organic_x_engine,
        "engine_x_engine": engine_x_engine,
        "mean_jaccard_vs_organic": round(sum(jaccards) / len(jaccards), 4) if jaccards else None,
        "evidence": {
            "study": "Grossman et al. 2026 (11,500 queries) via arXiv GEO critical survey 2607.14035",
            "external_jaccard_range": "0.11-0.18 (organic vs AIO vs Gemini)",
            "external_aio_outside_top10_pct": 53.0,
            "external_aio_outside_top100_pct": 27.0,
            "caveat": "SOVRA's organic set is the harvested corpus (crawl_depth-capped), "
                      "not Google's full organic top-100  -  outside_corpus_pct is a "
                      "lower bound on 'outside the organic set'.",
        },
        "method": ("Jaccard on domain sets: organic harvest vs per-engine "
                   "metadata.cited_urls; engine x engine pairwise; real sample "
                   "counts per cell"),
    }
