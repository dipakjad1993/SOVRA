"""Channel caveats  -  honest scope statements for access-channel bias.

2026 evidence (Lee, Zenodo 18679003): API answer channels produced 0%
Reddit citations across ChatGPT/Perplexity/Gemini/AI Mode, while web-UI
channels produced 44% (Google AI Mode), 20% (Perplexity) and 17%
(ChatGPT)  -  and 71%/46% on opinion/comparison queries. Reddit's influence
flows through a *training-data pathway* (mean Spearman rho=0.554 across 12
consumer categories) and a *web-UI retrieval pathway*; the API pathway
categorically suppresses it.

SOVRA harvests Reddit corpus documents directly (ugc_reddit) and samples
answers through paid search APIs. This module stamps the report with exactly
what each channel can and cannot see, so no operator over-reads a zero.
"""
from __future__ import annotations

from typing import Dict, List

from ..utils import get_logger

logger = get_logger("ragevda.analysis.channel_caveats")


def channel_caveats(config) -> Dict:
    """Build the channel-caveat block for report.json (fail-open, stdlib)."""
    answer_harvester = str(getattr(config, "answer_harvester", "off") or "off")
    ugc_reddit = bool(getattr(config, "ugc_reddit", True))
    include_reddit = bool(getattr(config, "include_reddit", True))
    api_channel = answer_harvester in ("brave", "tavily", "exa", "multi")

    caveats: List[Dict] = []

    if api_channel:
        caveats.append({
            "id": "reddit_api_channel",
            "severity": "high" if ugc_reddit else "medium",
            "title": "Reddit influence is undercounted in the answer-sampling channel",
            "detail": (
                "Answer samples are taken through search APIs. A 2026 "
                "access-channel study measured 0% Reddit citations across "
                "ChatGPT/Perplexity/Gemini/AI Mode APIs versus 44% (Google AI "
                "Mode), 20% (Perplexity) and 17% (ChatGPT) via web UIs  -  71% "
                "on opinion/comparison queries through AI Mode. Reddit brand "
                "consensus still shapes answers through training data "
                "(mean Spearman rho=0.554, 12 categories) and web-UI "
                "retrieval, but the API channel will show a Reddit zero."
            ),
            "what_we_do": (
                "Reddit is measured via direct corpus harvest (ugc_reddit="
                f"{ugc_reddit})  -  thread text enters the vector corpus even "
                "when the answer channel never cites it."
                if ugc_reddit else
                "ugc_reddit is OFF for this run  -  Reddit influence is not "
                "measured anywhere. Enable it for a complete picture."
            ),
            "source": "Lee 2026, Zenodo 18679003 (API vs web-UI citation channels)",
        })
    else:
        caveats.append({
            "id": "reddit_api_channel",
            "severity": "info",
            "title": "No live answer sampling in this run",
            "detail": (
                "answer_harvester=off  -  no API-channel claims are made. "
                "Reddit influence is measured only through the harvested "
                "corpus."
            ),
            "what_we_do": "Corpus-only mode; enable answer_harvester for live engine sampling.",
            "source": "config.answer_harvester",
        })

    if not include_reddit:
        caveats.append({
            "id": "reddit_excluded",
            "severity": "medium",
            "title": "Reddit excluded from this audit (include_reddit=false)",
            "detail": (
                "Reddit is the highest-correlating UGC surface with AI "
                "visibility (r=0.75 across 75,000 brands, Ahrefs Nov 2026; "
                "r=0.554 training-data consensus, Lee 2026). Excluding it "
                "systematically lowers measured earned-media coverage."
            ),
            "what_we_do": "Report scope excludes Reddit; comparisons vs peers who include it are conservative.",
            "source": "config.include_reddit",
        })

    return {
        "caveats": caveats,
        "channel_model": {
            "corpus_harvest": "Reddit/YouTube threads ingested as documents (vector corpus)",
            "answer_sampling": ("search APIs (Brave/Tavily/Exa)  -  undercounts "
                                "Reddit by channel design" if api_channel else "off"),
            "training_pathway": "model weights absorb community consensus (rho=0.554)",
            "ui_pathway": "web-UI retrieval cites Reddit (44% AI Mode / 20% Perplexity / 17% ChatGPT)",
        },
        "method": "static sourced channel model + config-driven activation; no synthesis",
    }
