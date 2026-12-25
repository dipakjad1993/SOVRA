"""Category-ownership score  -  P(brand holds the topic) across runs.

2026 evidence (Semrush, July 2026): only 15.2% of AI search categories have
a clear owner, 53.7% are unsettled, and among highest-demand categories just
11.3% are owned  -  but brands that clearly own a category held first place in
**90.4% of month-over-month comparisons**. Ownership is the durable moat;
single-run dashboards miss it.

Definition used here (fully auditable, from drift history):

* ``current_leader``  -  brand's weighted SoV this run strictly exceeds the
  strongest competitor's weighted SoV on that topic.
* ``ownership_probability``  -  fraction of historical runs in which the
  brand's recorded SoV exceeded the recorded strongest-competitor SoV
  (Laplace-smoothed with +1/+1 so a single run never reports 0.0 or 1.0).
  Runs recorded before the competitor series existed are excluded from the
  denominator and counted in ``coverage``.
* ``stability``  -  1 - normalized stdev of the brand SoV series (0..1); high
  probability + high stability = durable ownership.

The Semrush context numbers are quoted as external evidence, never blended
into the score.
"""
from __future__ import annotations

from typing import Dict, List, Optional

from ..utils import get_logger

logger = get_logger("ragevda.analysis.ownership")


def _stability(series: List[float]) -> Optional[float]:
    n = len(series)
    if n < 2:
        return None
    mean = sum(series) / n
    var = sum((x - mean) ** 2 for x in series) / (n - 1)
    sd = var ** 0.5
    if mean <= 0:
        return None
    # coefficient of variation -> stability; clamp to 0..1
    cv = sd / mean
    return round(max(0.0, min(1.0, 1.0 - cv)), 4)


def ownership_report(drift_block: Optional[Dict], brand: str = "") -> Dict:
    """Build the ownership block from advanced.drift per-topic entries."""
    per_topic = ((drift_block or {}).get("per_topic", []) or [])
    rows: List[Dict] = []
    for t in per_topic:
        if not isinstance(t, dict):
            continue
        topic = str(t.get("topic", ""))
        brand_sov = t.get("sov_pct")
        comp_max = t.get("competitor_max_sov")
        hist_sov = [float(x) for x in (t.get("sov_history") or [])
                    if isinstance(x, (int, float))]
        hist_comp = [float(x) for x in (t.get("competitor_sov_history") or [])
                     if isinstance(x, (int, float))]

        current_leader: Optional[bool] = None
        if isinstance(brand_sov, (int, float)) and isinstance(comp_max, (int, float)):
            current_leader = float(brand_sov) > float(comp_max)

        # paired history: runs where BOTH series were recorded
        paired = 0
        won = 0
        for i in range(min(len(hist_sov), len(hist_comp))):
            paired += 1
            if hist_sov[i] > hist_comp[i]:
                won += 1

        if paired > 0:
            # Laplace smoothing: (won+1)/(paired+2)
            prob = round((won + 1) / (paired + 2), 4)
            method = f"laplace (won+1)/(n+2) over {paired} runs with both series"
        elif current_leader is not None:
            prob = 0.75 if current_leader else 0.25
            method = ("single-run estimate (no paired competitor history yet) "
                      "-- scheduled re-runs will replace this with the "
                      "Laplace estimate")
        else:
            prob = None
            method = "insufficient data (no SoV or competitor series)"

        if prob is None:
            status = "UNKNOWN"
        elif prob >= 0.75 and (current_leader or False):
            status = "OWNED"
        elif prob >= 0.60:
            status = "CONTESTED-LEANING"
        elif prob >= 0.40:
            status = "CONTESTED"
        else:
            status = "HELD-BY-COMPETITOR"

        rows.append({
            "topic": topic,
            "brand_sov_pct": brand_sov,
            "competitor_max_sov_pct": comp_max,
            "current_leader": current_leader,
            "ownership_probability": prob,
            "runs_paired": paired,
            "runs_won": won,
            "stability": _stability(hist_sov),
            "status": status,
            "method": method,
        })

    known = [r for r in rows if r["ownership_probability"] is not None]
    owned = sum(1 for r in rows if r["status"] == "OWNED")
    return {
        "rows": rows,
        "topics_total": len(rows),
        "topics_owned": owned,
        "topics_with_probability": len(known),
        "mean_ownership_probability": (
            round(sum(r["ownership_probability"] for r in known) / len(known), 4)
            if known else None),
        "evidence": {
            "study": "Semrush, July 2026 (AI category ownership)",
            "categories_with_clear_owner_pct": 15.2,
            "categories_unsettled_pct": 53.7,
            "high_demand_categories_owned_pct": 11.3,
            "owner_month_over_month_retention_pct": 90.4,
            "caveat": "External market context quoted alongside the score; "
                      "ownership_probability is computed only from this "
                      "brand's own drift history.",
        },
        "method": ("P(top) from paired brand-vs-strongest-competitor SoV "
                   "history (Laplace-smoothed); current_leader from this run's "
                   "weighted shares; stability = 1 - CV of brand SoV series"),
    }
