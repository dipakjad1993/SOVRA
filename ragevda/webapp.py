"""SOVRA local web application.

A self-contained Flask app that provides:

* A **start page** with the five core inputs (brand, topics, competitors,
  crawl depth, locality) plus advanced inputs 6-11 and engine tuning.
* **Real-time tracking** through Server-Sent Events (polling fallback): each
  job emits real phase markers, incremental log lines and an elapsed timer.
* **A jobs board** with queued/running/failed/done states, retry, cancel and
  per-job deep links (``/jobs/<id>`` restores the working step).
* **Real outputs**  -  dashboard, CSVs, JSON, PDF and a one-click ZIP bundle.
* **Settings / integrations**  -  SearXNG, Ollama, Slack webhook and API key
  managed in the UI instead of YAML only.
* **One shell** across every page: consistent nav, theme and density controls.

Run with:
    python -m ragevda.webapp            # http://127.0.0.1:8765
or:
    python -m ragevda.cli web
"""

from __future__ import annotations

import json
import logging
import os
import re
import sqlite3
import threading
import time
import uuid
import zipfile
from datetime import datetime, timezone
from html import escape as _html_escape
from typing import Dict

from flask import Flask, Response, request, send_from_directory, redirect

from .tracking import (load_runs, brands, runs_for_brand, diff_runs,
                        trend_chart)
from .scheduler import Scheduler, Schedule


def _lazy_narrative():
    from .reporting import narrative as _n
    return _n


def _lazy_deep():
    from .reporting import deep_analysis as _d
    return _d


def _lazy_style():
    from .reporting.theme import get_style as _g
    return _g

logger = logging.getLogger("ragevda.webapp")


def _load_job_data(job: str):
    """Load a finished job's report.json, or None if missing/unreadable."""
    p = os.path.join(WEB_OUTPUT, "jobs", job, "report.json")
    if not os.path.exists(p):
        return None
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return None

JOBS: Dict[str, Dict] = {}
JOBS_LOCK = threading.Lock()  # guards JOBS create/update/read across worker threads
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB_OUTPUT = os.path.join(ROOT, "web_output")
SCHEDULER = Scheduler()

# Persistent job store (SQLite) mirrors JOBS so jobs survive restarts and N
# users can queue concurrently. JOBS dict remains as a live-view cache.
try:
    from . import jobs_store as _jobs_store
    _jobs_store.init(WEB_OUTPUT)
    _USE_JOB_STORE = True
except Exception:  # noqa: BLE001
    _USE_JOB_STORE = False

# Bounded worker pool (replaces unbounded per-job threads + single-flight).
import concurrent.futures as _fut
_WORKERS = int(os.environ.get("RAGEVDA_WORKERS", "1"))
_POOL = _fut.ThreadPoolExecutor(max_workers=max(1, _WORKERS))

try:
    _WEB_STYLE = _lazy_style()("webapp")
except Exception:  # theme module pulls zero heavy deps; guard anyway
    _WEB_STYLE = ""

WEB_STYLE = _WEB_STYLE

# Order matters: first matching keyword wins.
# Note: the pipeline's own "audit complete" log line must NOT be mapped to 100  - 
# it can arrive while other worker threads are still flushing logs (which would
# leave the bar at 100% + a stale stage while work continues). Only the wrapper
# in _run_job() sets 100, strictly after run() returned.
_PROGRESS_RULES = [
    ("wrote HTML dashboard", 98, "Generating HTML dashboard"),
    ("wrote CSV", 96, "Generating CSV reports"),
    ("generating CSV reports", 95, "Generating CSV reports"),
    ("wrote JSON report", 94, "Generating JSON report"),
    ("persisting corpus", 93, "Persisting results"),
    ("freshness validation", 93, "Validating source freshness"),
    ("audit complete", 99, "Finalizing results"),
    ("context built", 85, "Building graphs & metrics"),
    ("advanced engines", 89, "Running advanced engines"),
    ("generating recommendations", 88, "Generating recommendations"),
    ("invisibility analysis", 87, "Scoring invisibility"),
    ("citation-gap analysis", 86, "Scoring citation gaps"),
    ("proximity analysis", 86, "Scoring vector proximity"),
    ("building analysis context", 75, "Analyzing semantics"),
    ("corpus built", 74, "Corpus built"),
    ("corpus size", 74, "Corpus built"),
    ("dedupe corpus", 73, "De-duplicating corpus"),
    ("augmenting corpus", 40, "Augmenting corpus (feeds/UGC)"),
    ("ugc harvest", 44, "Harvesting UGC (reddit/youtube/tiktok)"),
    ("ugc budget exhausted", 50, "UGC time-box reached  -  continuing"),
    ("answer harvest", 52, "Harvesting live answers"),
    ("harvest plan", 8, "Planning search queries"),
    ("downloading sentiment model", 91, "Downloading sentiment model (one-time)"),
    ("sentiment scored", 92, "Auditing brand sentiment"),
    ("scoring sentiment", 90, "Auditing brand sentiment"),
    ("entity centroid", 84, "Building entity centroids"),
    ("scanned mentions", 78, "Scanning entity mentions"),
    ("chunked", 76, "Chunking documents"),
    ("embedded", None, "Embedding documents"),  # special-cased below
    ("embedding", 80, "Embedding documents"),
    ("harvested", 72, "Corpus built"),
    ("capped candidates", 38, "Preparing fetch list"),
    ("harvest deadline", 71, "Harvest time-box reached  -  continuing"),
    ("fetched", None, "Fetching pages"),          # special-cased below
    ("fetching", 42, "Fetching pages"),
    ("raw results", None, "Harvesting search results"),  # special-cased below
    ("still working", None, "Still working"),     # special-cased below (heartbeat)
    ("starting audit", 6, "Initializing pipeline"),
]


def _progress_from_msg(job: Dict, msg: str) -> None:
    if job.get("status") == "done":
        # a late/flushed worker log must never move the bar off 100 or flip
        # the stage after the audit already finished
        return
    low = msg.lower()
    prog = job.get("progress", 0)
    stage = job.get("stage", "")
    for keyword, value, label in _PROGRESS_RULES:
        if keyword.lower() in low:
            if keyword == "still working":
                # Heartbeat from the worker watchdog: prove liveness without
                # jumping stages. Nudge at most +1, capped below "done".
                job["progress"] = min(99, int(job.get("progress", 0)) + 1)
                m = re.search(r"still working:\s*(.+?)\s*\(\d+s", msg, re.I)
                if m:
                    job["stage"] = f"Still working: {m.group(1).strip()[:80]}"
                return
            if keyword == "fetched":
                m = re.search(r"fetched (\d+)/(\d+)", msg)
                if m:
                    x, y = int(m.group(1)), int(m.group(2)) or 1
                    job["progress"] = min(70, 42 + int(x / y * 28))
                job["stage"] = f"Fetching pages ({m.group(1)}/{m.group(2)})" if m else "Fetching pages"
                return
            if keyword == "raw results":
                job["progress"] = min(35, prog + 3)
                job["stage"] = "Harvesting search results"
                return
            if keyword == "embedded":
                m = re.search(r"embedded (\d+)/(\d+)", msg)
                if m:
                    x, y = int(m.group(1)), int(m.group(2)) or 1
                    job["progress"] = min(89, 80 + int(x / y * 9))
                job["stage"] = "Embedding documents"
                return
            if value is not None:
                job["progress"] = max(prog, value)
                job["stage"] = label
                return
    # unknown lines keep current progress


# ---------------------------------------------------------------------------
# Form helpers  -  explicit boolean parsing (unchecked is not explicit false)
# ---------------------------------------------------------------------------
def _parse_bool(value, default: bool = False) -> bool:
    if value is None:
        return default
    low = str(value).strip().lower()
    if low in ("1", "true", "on", "yes", "checked"):
        return True
    if low in ("0", "false", "off", "no", ""):
        return False
    return True


def _parse_float(value, default: float) -> float:
    try:
        if value is None or str(value).strip() == "":
            return default
        return float(str(value).strip())
    except (TypeError, ValueError):
        return default


def _parse_int(value, default: int) -> int:
    try:
        if value is None or str(value).strip() == "":
            return default
        return int(float(str(value).strip()))
    except (TypeError, ValueError):
        return default


# ---------------------------------------------------------------------------
# Live log handler -> per-job log list (for polling)
# ---------------------------------------------------------------------------
class _JobLogHandler(logging.Handler):
    def __init__(self, job_id: str):
        super().__init__()
        self.job_id = job_id

    def emit(self, record: logging.LogRecord) -> None:
        try:
            msg = self.format(record)
            with JOBS_LOCK:
                j = JOBS.get(self.job_id)
                if not j:
                    return
                j["logs"].append(msg)
                if len(j["logs"]) > 800:
                    j["logs"] = j["logs"][-800:]
                _progress_from_msg(j, msg)
        except Exception:  # noqa: BLE001
            pass


# ---------------------------------------------------------------------------
# Start page HTML
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# App factory
# ---------------------------------------------------------------------------
def _start_run(profile: dict) -> str:
    """Build a RunConfig from a profile dict and launch a background audit.

    Returns the new job id. Used by both the UI ('/run') and the scheduler, so
    scheduled runs land in the same ``web_output/jobs`` store and appear in
    History/Trends automatically.

    Concurrency: jobs queue persistently (SQLite) with a bounded worker pool
    runs ONE audit at a time. A second submission while one is running raises a
    friendly error instead of launching a parallel run whose logs/progress would
    cross-contaminate the first job's live view.
    """
    # Persistent queue: no single-flight rejection; concurrency is bounded
    # by the worker pool (RAGEVDA_WORKERS). Queue depth is unlimited.
    pass
    from .config import RunConfig

    brand = (profile.get("target_brand") or "").strip()
    topics = [t.strip() for t in (profile.get("industry_topics") or []) if t and t.strip()]
    comps = [c.strip() for c in (profile.get("competitor_entities") or []) if c and c.strip()]
    if not brand or not topics or not comps:
        raise ValueError("brand, industry_topics and competitor_entities are required")
    try:
        depth = int(profile.get("crawl_depth") or 50)
    except ValueError:
        depth = 50
    try:
        hrt = float(profile.get("high_relevance_threshold") or 0.70)
    except ValueError:
        hrt = 0.70

    def _int(v, default):
        try:
            return int(v)
        except (TypeError, ValueError):
            return default

    def _float(v, default):
        try:
            return float(v)
        except (TypeError, ValueError):
            return default

    # "Entity|weight" or "Entity|alias1,alias2"  -  feeds both weights & ontology.
    ontology = {}
    entity_weights: Dict[str, float] = {}
    for line in (profile.get("entity_weighting") or profile.get("ontology_aliases") or "").splitlines():
        line = line.strip()
        if not line or "|" not in line:
            continue
        entity, value = line.split("|", 1)
        entity = entity.strip()
        value = value.strip()
        if not entity:
            continue
        try:
            w = float(value)
            if w > 0:
                entity_weights[entity] = w
            continue
        except ValueError:
            pass
        aliases = [a.strip() for a in value.split(",") if a.strip()]
        if aliases:
            ontology.setdefault(entity, [])
            ontology[entity].extend(a for a in aliases if a not in ontology[entity])

    feed_list = [f.strip() for f in (profile.get("content_feeds") or "").splitlines() if f.strip()]
    serp_footprints = [s.strip() for s in (profile.get("serp_footprints") or "").splitlines() if s.strip()]
    corpus_files = [c.strip() for c in (profile.get("corpus_files") or "").splitlines() if c.strip()]
    query_templates = {}
    for line in (profile.get("query_templates") or "").splitlines():
        if "|" not in line:
            continue
        intent, pattern = line.split("|", 1)
        intent, pattern = intent.strip(), pattern.strip()
        if intent and pattern:
            query_templates[intent] = pattern
    _em_default = "Google AI Overviews, Google AI Mode, ChatGPT, Gemini, Claude, Perplexity, Bing AI Mode, Grok, Meta AI, DeepSeek"
    _em = profile.get("engine_matrix")
    if isinstance(_em, list):
        engine_list = [str(e).strip() for e in _em if str(e).strip()]
    else:
        engine_list = [e.strip() for e in (_em or _em_default).split(",") if e.strip()]

    cfg = RunConfig(
        target_brand=brand,
        industry_topics=topics,
        competitor_entities=comps,
        crawl_depth=depth,
        locality=profile.get("locality") or None,
        harvester=profile.get("harvester") or "multi",
        prefer_searxng=bool(profile.get("prefer_searxng")),
        searxng_base_url=profile.get("searxng_base_url") or None,
        corpus_dir=profile.get("corpus_dir") or None,
        corpus_files=corpus_files,
        embedding_model=profile.get("embedding_model") or "nomic-ai/nomic-embed-text-v1.5",
        spacy_model=profile.get("spacy_model") or "en_core_web_sm",
        auto_threshold=bool(profile.get("auto_threshold", True)),
        high_relevance_threshold=hrt,
        search_intent=profile.get("search_intent") or "informational",
        query_templates=query_templates,
        ontology_aliases=ontology,
        entity_weighting=entity_weights,
        entity_domains={},
        content_feeds=feed_list,
        serp_footprints=serp_footprints,
        chunk_tokens=_int(profile.get("chunk_tokens"), 512),
        chunk_overlap_tokens=_int(profile.get("chunk_overlap_tokens"), 64),
        target_entity_density=_float(profile.get("target_entity_density"), 0.015),
        top_k_retrieval=_int(profile.get("top_k_retrieval"), 5),
        engine_matrix=engine_list,
        ollama_base_url=profile.get("ollama_base_url") or None,
        ollama_model=profile.get("ollama_model") or "llama3",
        use_llm=bool(profile.get("use_llm", True)),
        synthetic_query_count=_int(profile.get("synthetic_query_count"), 12),
        max_pages=_int(profile.get("max_pages"), 200),
        max_search_queries=_int(profile.get("max_search_queries"), 120),
        dedupe_near=bool(profile.get("dedupe_near", True)),
        require_real_models=bool(profile.get("require_real_models", True)),
        drift_history_keep=_int(profile.get("drift_history_keep"), 60),
        answer_harvester=profile.get("answer_harvester") or "multi",
        answer_repeats=_int(profile.get("answer_repeats"), 5),
        output_dir=os.path.join(WEB_OUTPUT, "jobs", "temp"),
    )
    job_id = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
    job_dir = os.path.join(WEB_OUTPUT, "jobs", job_id)
    os.makedirs(job_dir, exist_ok=True)
    cfg.output_dir = job_dir
    with JOBS_LOCK:
        JOBS[job_id] = {
            "status": "queued", "logs": [], "progress": 2,
            "stage": "Queued", "dir": job_dir, "error": "", "profile": profile,
        }
    if _USE_JOB_STORE:
        try:
            _jobs_store.create(job_id, job_dir, profile)
        except Exception:
            pass
    _POOL.submit(_worker, job_id, cfg)
    return job_id


_PAGE_CSS = WEB_STYLE + """
/* ---- compact history / schedules pages (enterprise, theme-correct) ---- */
.wrap{max-width:1280px;margin:0 auto;padding:26px 24px 56px}
body{font-family:var(--m3-font)}
section{margin:32px 0}
h2{display:flex;align-items:center;gap:9px;font-family:var(--m3-font);font-size:19px;font-weight:700;
  color:var(--m3-on-surface);margin:0 0 14px;letter-spacing:-.2px}
h2::before{content:"";width:4px;height:19px;border-radius:var(--m3-shape-full);
  background:linear-gradient(180deg,var(--m3-primary),var(--m3-tertiary))}
table{width:100%;border-collapse:collapse;margin-top:6px;font-size:13px;background:var(--m3-surface-container-low);
  border:1px solid var(--m3-outline-variant);border-radius:var(--m3-shape-m);overflow:hidden;
  box-shadow:var(--m3-shadow-1)}
th,td{text-align:left;padding:12px 14px;border-bottom:1px solid var(--m3-outline-variant);vertical-align:top}
th{color:var(--m3-on-surface-variant);text-transform:uppercase;font-size:10.5px;letter-spacing:.7px;
  background:var(--m3-surface-container);font-weight:700}
tbody tr:last-child td{border-bottom:none}
tbody tr:hover{background:color-mix(in srgb,var(--m3-primary) 8%,transparent)}
.row-good{background:color-mix(in srgb,var(--m3-tertiary) 14%,transparent) !important}
.row-bad{background:color-mix(in srgb,var(--m3-error) 15%,transparent) !important}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:16px;margin:16px 0 8px}
.kpi{background:var(--m3-surface-container-low);border:1px solid var(--m3-outline-variant);
  border-radius:var(--m3-shape-m);padding:18px 20px;box-shadow:var(--m3-shadow-1)}
.kpi .v{font-family:var(--m3-font);font-size:28px;font-weight:800;color:var(--m3-on-surface)}
.kpi .l{color:var(--m3-on-surface-variant);font-size:11px;text-transform:uppercase;letter-spacing:.6px;margin-top:4px}
select,input,textarea{background:var(--m3-surface-container-high);color:var(--m3-on-surface);
  border:1px solid var(--m3-outline-variant);border-radius:var(--m3-shape-s);padding:10px 12px;font-size:13px;
  font-family:var(--m3-font);transition:.15s}
select:focus,input:focus,textarea:focus{outline:none;border-color:var(--m3-primary);
  box-shadow:0 0 0 3px color-mix(in srgb,var(--m3-primary) 26%,transparent)}
textarea{width:100%;min-height:76px;resize:vertical}
.inline{display:flex;gap:12px;align-items:flex-end;flex-wrap:wrap;margin:8px 0}
.inline label{color:var(--m3-on-surface-variant);font-size:12px;margin:0 0 4px}
button,input[type=submit]{background:var(--m3-primary);color:var(--m3-on-primary);border:none;padding:11px 20px;
  border-radius:var(--m3-shape-s);cursor:pointer;font-size:13px;font-weight:800;font-family:var(--m3-font);
  box-shadow:var(--m3-shadow-1);transition:.18s}
button:hover,input[type=submit]:hover{filter:brightness(1.06);transform:translateY(-1px)}
.muted{color:var(--m3-on-surface-variant)}
.footer{color:var(--m3-on-surface-variant);font-size:12.5px;margin-top:14px;line-height:1.7}
.card{background:var(--m3-surface-container-low);border:1px solid var(--m3-outline-variant);
  border-radius:var(--m3-shape-m);padding:20px 22px;margin-top:14px;box-shadow:var(--m3-shadow-1)}
code{background:var(--m3-surface-container-high);padding:1px 6px;border-radius:6px;font-size:12px}
.topnav{display:flex;gap:10px;margin-bottom:22px;flex-wrap:wrap}
.topnav a{background:var(--m3-surface-container-high);border:1px solid var(--m3-outline-variant);
  color:var(--m3-on-surface);padding:9px 16px;border-radius:var(--m3-shape-xs);font-size:13px;
  text-decoration:none;font-weight:700;transition:.16s}
.topnav a:hover{border-color:var(--m3-primary);color:var(--m3-primary);transform:translateY(-1px);
  box-shadow:var(--m3-shadow-1)}
/* ---- 2026 responsive hardening: bento -> single column <768px, lazy charts,
   paginated tables, system-font fallback, prefers-color-scheme ---- */
@media(max-width:768px){.bento{grid-template-columns:1fr}
  .bento .card{grid-column:span 12}.hero{padding:20px 16px}
  table{display:block;overflow-x:auto;-webkit-overflow-scrolling:touch}}
@media(prefers-color-scheme:light){:root{color-scheme:light}}
body{font-family:var(--m3-font,Google Sans,Roboto Flex,system-ui,-apple-system,'Segoe UI',Roboto,sans-serif)}
img,canvas,iframe,svg{max-width:100%;height:auto}
img[loading],canvas[loading]{content-visibility:auto}
.m3-table-wrap{overflow-x:auto}
tr[data-page-hidden="1"]{display:none}
@media(max-width:720px){.kpis{grid-template-columns:1fr 1fr}.kpi .v{font-size:22px}}
"""


_NAV_ITEMS = [
    ("/", "audit", "Audit"),
    ("/jobs", "jobs", "Jobs"),
    ("/history", "history", "History &amp; Trends"),
    ("/schedules", "schedules", "Schedules"),
    ("/settings", "settings", "Settings"),
]

_SHELL_CSS = """
body.light,.light{--m3-primary:#2563eb;--m3-on-primary:#fff;--m3-primary-container:#dbeafe;--m3-on-primary-container:#1e3a8a;
  --m3-secondary:#475569;--m3-secondary-container:#e2e8f0;--m3-on-secondary-container:#0f172a;
  --m3-tertiary:#0f766e;--m3-surface:#f8fafc;--m3-surface-container-low:#ffffff;--m3-surface-container:#f1f5f9;
  --m3-surface-container-high:#e8eef5;--m3-surface-container-highest:#dde6f0;--m3-on-surface:#0f172a;
  --m3-on-surface-variant:#475569;--m3-outline:#94a3b8;--m3-outline-variant:#d7e1ea;--m3-error:#dc2626;
  --m3-error-container:#fee2e2;--m3-on-error-container:#7f1d1d;--m3-scrim:rgba(15,23,42,.32)}
*{box-sizing:border-box}body{margin:0;background:var(--m3-surface);color:var(--m3-on-surface);
  font-family:Inter,ui-sans-serif,system-ui,-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;line-height:1.5;-webkit-font-smoothing:antialiased}
.skip-link{position:absolute;left:-9999px;top:0;z-index:200;background:var(--m3-primary);color:var(--m3-on-primary);
  padding:12px 18px;border-radius:0 0 12px 0;font-weight:700}.skip-link:focus{left:0}
.shell-bar{position:sticky;top:0;z-index:20;display:flex;gap:10px;align-items:center;max-width:1400px;margin:0 auto;padding:14px 24px;flex-wrap:wrap;background:color-mix(in srgb,var(--m3-surface) 90%,transparent);backdrop-filter:saturate(140%) blur(14px);border-bottom:1px solid var(--m3-outline-variant)}
.shell-brand{display:flex;gap:10px;align-items:center;margin-right:10px;text-decoration:none;color:var(--m3-on-surface);font-size:18px;font-weight:700;letter-spacing:-.02em}
.shell-logo{width:34px;height:34px;border-radius:10px;background:linear-gradient(135deg,#2563eb,#1d4ed8);color:#fff;
  display:flex;align-items:center;justify-content:center;font-weight:800;font-size:13px}
.shell-nav{display:flex;gap:4px;align-items:center;flex-wrap:wrap;margin-left:auto}
.shell-nav a,.shell-tool{padding:9px 12px;border-radius:10px;text-decoration:none;font-weight:600;font-size:13px;
  min-height:24px;display:inline-flex;align-items:center;color:var(--m3-on-surface-variant);background:transparent;
  border:1px solid transparent;font-family:inherit}
.shell-nav a:hover,.shell-tool:hover{background:color-mix(in srgb,var(--m3-on-surface) 5%,transparent);color:var(--m3-on-surface)}
.shell-nav a[aria-current="page"]{background:color-mix(in srgb,var(--m3-primary) 12%,transparent);color:var(--m3-primary)}
.shell-tool{border-color:var(--m3-outline-variant);cursor:pointer}
.shell-wrap{max-width:1400px;margin:0 auto;padding:24px 24px 32px}
.shell-wrap:focus{outline:none}
h2{margin:0 0 6px;font-size:28px;letter-spacing:-.03em;font-weight:750} p{color:var(--m3-on-surface-variant);line-height:1.7}
.card{background:var(--m3-surface-container-low);border:1px solid var(--m3-outline-variant);border-radius:16px;padding:20px 22px;margin:16px 0;box-shadow:none}
table{width:100%;border-collapse:separate;border-spacing:0} th,td{padding:12px 12px;text-align:left;border-bottom:1px solid var(--m3-outline-variant);font-size:13px;vertical-align:middle}
th{font-size:12px;color:var(--m3-on-surface-variant);font-weight:650;white-space:nowrap;background:var(--m3-surface-container-low)}
tbody tr:hover{background:color-mix(in srgb,var(--m3-on-surface) 3%, transparent)}
a{color:var(--m3-primary)} .muted{color:var(--m3-on-surface-variant);font-size:13px}
.m3-btn{display:inline-flex;align-items:center;gap:8px;background:var(--m3-primary);color:var(--m3-on-primary);border:none;
  border-radius:10px;padding:10px 18px;font-weight:650;font-size:14px;cursor:pointer;text-decoration:none;font-family:inherit;min-height:42px}
.m3-btn.outlined{background:transparent;color:var(--m3-primary);border:1px solid var(--m3-outline-variant)}
.m3-input{background:var(--m3-surface);color:var(--m3-on-surface);border:1px solid var(--m3-outline-variant);
  border-radius:10px;padding:11px 14px;font:inherit;width:100%;min-height:44px}
.shell-footer{margin-top:28px;padding-top:18px;border-top:1px solid var(--m3-outline-variant);
  color:var(--m3-on-surface-variant);font-size:12px;display:flex;gap:12px;flex-wrap:wrap}
body.dense th,body.dense td{padding:7px 8px;font-size:12.5px} body.dense .card{padding:14px 16px}
body.dense h2{font-size:24px}
.page-head{display:flex;justify-content:space-between;gap:16px;align-items:flex-start;margin:8px 0 18px;flex-wrap:wrap}
.page-head p{margin:6px 0 0;max-width:760px}
.kpi-row{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:16px 0}
.kpi{padding:16px;border:1px solid var(--m3-outline-variant);border-radius:14px;background:var(--m3-surface-container-low)}
.kpi .v{font-size:24px;font-weight:750;letter-spacing:-.02em;font-variant-numeric:tabular-nums}
.kpi .l{font-size:12px;color:var(--m3-on-surface-variant);margin-top:4px}
@media (max-width:900px){.kpi-row{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media (max-width:600px){.shell-wrap,.shell-bar{padding-left:16px;padding-right:16px}.kpi-row{grid-template-columns:1fr}}
"""

_SHELL_SCRIPT = """
(function(){
  var l={};try{l=localStorage}catch(e){}
  var t=l.getItem('sovra-theme')||((window.matchMedia&&matchMedia('(prefers-color-scheme: light)').matches)?'light':'dark');
  document.body.classList.toggle('light',t==='light');document.body.setAttribute('data-theme',t);
  document.documentElement.style.colorScheme=t==='light'?'light':'dark';
  var mt=document.getElementById('metaTheme');if(mt)mt.setAttribute('content',t==='light'?'#F3EDF7':'#141218');
  var d=l.getItem('sovra-density')||'comfortable';document.body.classList.toggle('dense',d==='compact');
  var tb=document.getElementById('shellTheme'),db=document.getElementById('shellDensity');
  if(tb)tb.textContent=t==='light'?'Light':'Dark';
  if(db)db.textContent=d==='compact'?'Comfortable':'Compact';
  if(tb)tb.onclick=function(){var n=document.body.classList.contains('light')?'dark':'light';
    try{l.setItem('sovra-theme',n)}catch(e){}
    location.reload();};
  if(db)db.onclick=function(){var n=document.body.classList.contains('dense')?'comfortable':'compact';
    try{l.setItem('sovra-density',n)}catch(e){}location.reload();};
})();
"""


def _page(title: str, body: str, active: str = "") -> str:
    """One shell for every secondary page: same nav, theme, density, footer."""
    cur = ' aria-current="page"'
    links = "".join(
        f'<a href="{href}" data-nav="{key}"{cur if key == active else ""}>{label}</a>'
        for href, key, label in _NAV_ITEMS
    )
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#141218" id="metaTheme">
<title>{_html_escape(title)}  -  SOVRA</title><style>{_PAGE_CSS}{_SHELL_CSS}</style></head>
<body>
<a class="skip-link" href="#main">Skip to content</a>
<div class="shell-bar">
  <a class="shell-brand" href="/"><span class="shell-logo" aria-hidden="true">SV</span>SOVRA</a>
  <nav class="shell-nav" aria-label="Primary">{links}</nav>
  <button class="shell-tool" id="shellDensity" type="button" title="Toggle compact / comfortable density">Density</button>
  <button class="shell-tool" id="shellTheme" type="button" title="Toggle dark / light">Theme</button>
</div>
<div class="shell-wrap" id="main" tabindex="-1">
{body}
<div class="shell-footer">SOVRA 3.0.0 | local, zero-cost, fully auditable |
  <a href="/jobs">Jobs</a> | <a href="/history">History</a> | <a href="/schedules">Schedules</a> | <a href="/settings">Settings</a></div>
</div>
<script>{_SHELL_SCRIPT}</script>
</body></html>"""


def _sparkline(values) -> str:
    vals = [float(v) for v in values if isinstance(v, (int, float))]
    if len(vals) < 2:
        return ""
    lo, hi = min(vals), max(vals)
    span = (hi - lo) or 1.0
    pts = " ".join(f"{i * 95 / (len(vals) - 1):.1f},{20 - (v - lo) / span * 18:.1f}" for i, v in enumerate(vals))
    return (f'<svg class="spark" viewBox="0 0 96 22" role="img" aria-label="Trend: {lo:.1f} to {hi:.1f}">'
            f'<line class="base" x1="0" y1="21" x2="96" y2="21"/>'
            f'<polyline points="{pts}"/></svg>')


def _read_index(boot=None) -> str | Response:
    """Single source of truth: web_templates/index.html. No embedded fallback."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web_templates", "index.html")
    if not os.path.exists(path):
        return Response("index.html template is missing", status=500, mimetype="text/plain")
    with open(path, encoding="utf-8") as fh:
        html = fh.read()
    if "__M3_STYLE__" not in html:
        return Response("index.html template is missing __M3_STYLE__", status=500, mimetype="text/plain")
    html = html.replace("__M3_STYLE__", WEB_STYLE)
    if boot is not None:
        html = html.replace("window.__SOVRA_BOOT__=null;",
                            "window.__SOVRA_BOOT__=" + json.dumps(str(boot)) + ";")
    return html


_SETTINGS_FILE = os.path.join(WEB_OUTPUT, "ui_settings.json")
_SETTINGS_KEY_FILE = os.path.join(WEB_OUTPUT, ".settings.key")
_SETTINGS_SECRET_FIELDS = ("slack_webhook", "api_key", "gsc_credentials")
_SETTINGS_DEFAULTS = {
    "searxng_base_url": "", "ollama_base_url": "", "slack_webhook": "",
    "api_key": "", "gsc_credentials": "", "ga4_property": "", "tenant": "default",
    "rate_limit_per_min": 60,
}


def _settings_key() -> bytes:
    """Derive a 32-byte key from SOVRA_SETTINGS_KEY or a local 0600 key file."""
    import base64
    import secrets
    env = os.environ.get("SOVRA_SETTINGS_KEY", "")
    if env:
        material = env.encode("utf-8")
    else:
        key_file = os.path.join(
            os.path.dirname(os.path.abspath(_SETTINGS_FILE)), ".settings.key")
        os.makedirs(os.path.dirname(key_file), exist_ok=True)
        if os.path.exists(key_file):
            with open(key_file, "rb") as fh:
                material = fh.read().strip()
        else:
            material = base64.urlsafe_b64encode(secrets.token_bytes(32))
            with open(key_file, "wb") as fh:
                fh.write(material)
            try:
                os.chmod(key_file, 0o600)
            except OSError:
                pass
    import hashlib
    return hashlib.pbkdf2_hmac("sha256", material, b"SOVRA-ui-settings-v1", 100_000)


def _seal(value: str) -> str:
    """Authenticated stream encryption (stdlib only) for secrets at rest."""
    import base64
    import hashlib
    import hmac
    import secrets
    if not value or value.startswith("enc:v1:"):
        return value
    key = _settings_key()
    iv = secrets.token_bytes(16)
    ks = hashlib.sha256(key + iv).digest()
    raw = value.encode("utf-8")
    ct = bytes(b ^ ks[i % len(ks)] for i, b in enumerate(raw))
    mac = hmac.new(key, iv + ct, hashlib.sha256).digest()
    return "enc:v1:" + base64.urlsafe_b64encode(iv + ct + mac).decode("ascii")


def _unseal(value: str) -> str:
    import base64
    import hashlib
    import hmac
    if not isinstance(value, str) or not value.startswith("enc:v1:"):
        return value
    try:
        blob = base64.urlsafe_b64decode(value[len("enc:v1:"):])
        iv, ct, mac = blob[:16], blob[16:-32], blob[-32:]
        key = _settings_key()
        if not hmac.compare_digest(hmac.new(key, iv + ct, hashlib.sha256).digest(), mac):
            return ""
        ks = hashlib.sha256(key + iv).digest()
        return bytes(b ^ ks[i % len(ks)] for i, b in enumerate(ct)).decode("utf-8")
    except Exception:  # noqa: BLE001
        return ""


def load_settings() -> dict:
    out = dict(_SETTINGS_DEFAULTS)
    try:
        if os.path.exists(_SETTINGS_FILE):
            with open(_SETTINGS_FILE, encoding="utf-8") as fh:
                data = json.load(fh) or {}
            for k, v in data.items():
                out[k] = _unseal(v) if (k in _SETTINGS_SECRET_FIELDS and isinstance(v, str)) else v
    except Exception:  # noqa: BLE001
        pass
    return out


def save_settings(values: dict) -> None:
    current = load_settings()
    for key in _SETTINGS_DEFAULTS:
        if key in values:
            current[key] = values[key]
    on_disk = dict(current)
    for key in _SETTINGS_SECRET_FIELDS:
        if isinstance(on_disk.get(key), str):
            on_disk[key] = _seal(on_disk[key])
    os.makedirs(os.path.dirname(os.path.abspath(_SETTINGS_FILE)), exist_ok=True)
    with open(_SETTINGS_FILE, "w", encoding="utf-8") as fh:
        json.dump(on_disk, fh, indent=2)
    try:
        os.chmod(_SETTINGS_FILE, 0o600)
    except OSError:
        pass


def _notify_slack(job_id: str, status: str) -> None:
    hook = (load_settings().get("slack_webhook") or "").strip()
    if not hook.startswith("https://"):
        return
    try:
        from urllib.request import Request, urlopen
        payload = json.dumps({"text": f"SOVRA audit {job_id}: {status}  -  /jobs/{job_id}"}).encode()
        urlopen(Request(hook, data=payload, headers={"Content-Type": "application/json"}), timeout=5)
    except Exception as exc:  # noqa: BLE001
        logger.warning("slack notification failed: %s", exc)


_PENDING_DELETES: Dict[str, object] = {}
_LAST_PERSIST: Dict[str, float] = {}


def _persist_snapshot(job_id: str, snap: Dict, force: bool = False) -> None:
    if not _USE_JOB_STORE:
        return
    now = time.time()
    if not force and now - _LAST_PERSIST.get(job_id, 0) < 5:
        return
    _LAST_PERSIST[job_id] = now
    try:
        _jobs_store.update(job_id, status=snap["status"], progress=snap["progress"],
                           stage=snap["stage"], error=snap.get("error", ""))
    except Exception:  # noqa: BLE001
        pass


def render_history_page(brand: str = None, old_id: str = None, new_id: str = None) -> str:
    runs = load_runs()
    if not runs:
        return _page("History & Trends", """
        <div class="page-head">
          <div>
            <p class="muted" style="margin:0 0 6px;font-weight:600;letter-spacing:.04em;text-transform:uppercase;font-size:12px;">Performance tracking</p>
            <h2>History &amp; Trends</h2>
            <p>Track visibility movement across runs, compare deltas, and prove whether optimization work is improving AI-search presence.</p>
          </div>
        </div>
        <div class="empty-state">
          <h2>No audit history yet</h2>
          <p>Run your first audit to unlock trendlines, run-over-run comparisons, and evidence-backed progress reporting. The offline demo creates a complete sample workspace in under a minute.</p>
          <div class="empty-actions">
            <form method="post" action="/demo-run"><button class="m3-btn" type="submit">Run offline demo</button></form>
            <a class="m3-btn outlined" href="/demo">View sample report</a>
            <a class="m3-btn outlined" href="/">Configure a real audit</a>
          </div>
          <div class="sample"><b>What appears here:</b> composite visibility score, invisibility risk, per-run verdicts, topic movement, and direct links to evidence reports.</div>
        </div>""", "history")
    blist = brands(runs)
    if not brand or brand not in blist:
        brand = blist[0]
    br = runs_for_brand(runs, brand)
    latest = br[-1]
    chart = trend_chart(br, "both")
    spark = _sparkline([r.composite_sov for r in br])
    rows = "".join(
        f"<tr><td>{r.generated_at.strftime('%Y-%m-%d %H:%M')}</td><td>{r.doc_count}</td>"
        f"<td class='num'>{r.composite_sov}%</td><td class='num'>{r.rag_invisibility_index}%</td>"
        f"<td>{spark if r is br[-1] else ''}</td>"
        f"<td><a href='/jobs/{r.job_id}'>open report</a> | "
        f"<a href='/files/{r.job_id}/dashboard.html' target='_blank'>dashboard</a></td></tr>"
        for r in br
    )
    diff_html = ""
    if old_id and new_id and old_id != new_id:
        old = next((x for x in br if x.job_id == old_id), None)
        new = next((x for x in br if x.job_id == new_id), None)
        if old and new:
            drows = ""
            for d in diff_runs(new, old):
                label = ("IMPROVED" if d["improved"] else
                         ("WORSENED" if d["worsened"] else "FLAT"))
                cls = "status-improved" if d["improved"] else ("status-worsened" if d["worsened"] else "")
                drows += (
                    f"<tr><td>{d['topic']}</td>"
                    f"<td class='num'>{d['inv_old']}->{d['inv_new']} ({d['inv_delta']:+})</td>"
                    f"<td class='num'>{d['sov_old']}->{d['sov_new']} ({d['sov_delta']:+})</td>"
                    f"<td class='num'>{d['relevant_new']}</td>"
                    f"<td><span class='status-tag {cls}'>{label}</span></td></tr>"
                )
            diff_html = (
                f"<h2>Diff: {old.label} -> {new.label}</h2>"
                "<div class='m3-table-wrap'><table class='m3-table'><thead><tr><th scope='col'>Topic</th>"
                "<th scope='col'>Invisibility % (old->new)</th>"
                "<th scope='col'>Share of Voice % (old->new)</th><th scope='col'>Relevant docs (new)</th>"
                "<th scope='col'>Status</th></tr></thead>"
                f"<tbody>{drows}</tbody></table></div>"
                "<div class='footer'>Status is written in words as well as colour. "
                "Deltas are computed from the real per-topic metrics of each run.</div>"
            )
    brand_opts = "".join(
        f"<option value='{b}' {'selected' if b == brand else ''}>{b}</option>" for b in blist)
    run_opts = "".join(
        f"<option value='{r.job_id}'>{r.generated_at.strftime('%m-%d %H:%M')} "
        f"(SoV {r.composite_sov}%)</option>" for r in br)
    body = f"""
    <form method="get" class="inline">
      <label>Brand:</label>
      <select name="brand" aria-label="Brand to show" onchange="this.form.submit()">{brand_opts}</select>
    </form>
    <div class="kpis">
      <div class="kpi"><div class="v" style="color:var(--m3-tertiary)">{latest.composite_sov}%</div>
        <div class="l">Latest Vector SoV</div></div>
      <div class="kpi"><div class="v" style="color:var(--m3-error)">{latest.rag_invisibility_index}%</div>
        <div class="l">Latest Invisibility</div></div>
      <div class="kpi"><div class="v">{len(br)}</div><div class="l">Runs tracked</div></div>
      <div class="kpi"><div class="v">{latest.doc_count}</div><div class="l">Latest corpus docs</div></div>
    </div>
    <section><h2>Trend over time  -  {brand}</h2>{chart}
      <div class="footer">Each point is one real live audit. Re-run (or schedule) the
      same brand+topics to extend the timeline.</div></section>
    <section><h2>All runs for {brand}</h2>
      <p class="gen-stamp">Latest audit generated <b>{latest.generated_at.strftime('%Y-%m-%d %H:%M UTC')}</b> | {len(br)} runs tracked.</p>
      <div class="m3-table-wrap"><table class="m3-table"><thead><tr><th scope='col'>When</th><th scope='col'>Docs</th><th scope='col'>SoV %</th>
      <th scope='col'>Invisibility %</th><th scope='col'>Trend (SoV)</th><th scope='col'>Report</th></tr></thead><tbody>{rows}</tbody></table></div></section>
    <section><h2>Compare two runs (per-topic diff)</h2>
      <form method="get" class="inline">
        <input type="hidden" name="brand" value="{brand}">
        <label for="cmp-old">From:</label>
        <select id="cmp-old" name="old_id" aria-label="Baseline audit run">{run_opts}</select>
        <span>-></span>
        <label for="cmp-new">To:</label>
        <select id="cmp-new" name="new_id" aria-label="Comparison audit run">{run_opts}</select>
        <button>Compare</button>
      </form>
      {diff_html}
    </section>
    """
    return _page("History & Trends", body, "history")


def render_schedules_page() -> str:
    scheds = SCHEDULER.list()
    items = ""
    for s in scheds:
        nr = s.next_run()
        state = "ENABLED" if s.enabled else "PAUSED"
        state_cls = "status-strength" if s.enabled else ""
        items += (
            f"<tr><td>{_html_escape(s.name)}</td><td>{_html_escape(s.brand)}</td>"
            f"<td class='num'>{s.interval_minutes} min</td>"
            f"<td><span class='status-tag {state_cls}'>{state}</span></td>"
            f"<td>{s.last_run or 'never'}</td>"
            f"<td>{nr.strftime('%Y-%m-%d %H:%M') if nr else '-'}</td>"
            f"<td><button type='button' class='job-actions danger' data-delete-id='{s.id}'"
            f" aria-label='Delete schedule {_html_escape(s.name)}'>Delete</button>"
            f"<noscript><a href='/schedules?delete={s.id}'>delete</a></noscript></td></tr>"
        )
    if not items:
        items = ("<tr><td colspan='7' class='muted'>No schedules yet. Create one below "
                 "to monitor a brand automatically.</td></tr>")
    body = f"""
    <section><h2>Active repeating audits</h2>
      <div class="m3-table-wrap"><table class="m3-table"><thead><tr><th scope='col'>Name</th><th scope='col'>Brand</th>
      <th scope='col'>Interval</th><th scope='col'>State</th>
      <th scope='col'>Last run</th><th scope='col'>Next run</th><th scope='col'>Actions</th></tr></thead><tbody>{items}</tbody></table></div>
      <div class="footer">The scheduler fires due profiles in the background (every 20s
      check). Each fire runs a full live audit and writes a normal report, so it shows
      up in <a href="/history">History &amp; Trends</a> automatically. Deletions ask for
      confirmation and can be undone for 10 seconds.</div>
    </section>
    <section><h2>New repeating audit</h2>
      <form method="post" action="/schedules" class="card">
        <div class="inline"><div><label for="sch-name">Name</label><br>
          <input id="sch-name" name="name" placeholder="Weekly brand visibility check" style="min-width:200px"></div>
          <div><label for="sch-brand">Target brand</label><br>
          <input id="sch-brand" name="target_brand" required style="min-width:200px"></div></div>
        <div><label for="sch-topics">Industry topics (one per line or comma-separated)</label><br>
          <textarea id="sch-topics" name="industry_topics" required></textarea></div>
        <div><label for="sch-comps">Competitors (one per line or comma-separated)</label><br>
          <textarea id="sch-comps" name="competitor_entities" required></textarea></div>
        <div class="inline">
          <div><label for="sch-interval">Repeat every</label><br>
            <input id="sch-interval" type="number" name="interval_value" value="6" min="1" style="width:80px">
            <label for="sch-unit" class="sr-only">Interval unit</label>
            <select id="sch-unit" name="interval_unit"><option value="min">minutes</option>
            <option value="hour" selected>hours</option>
            <option value="day">days</option></select></div>
          <div><label for="sch-depth">Crawl depth</label><br>
            <input id="sch-depth" name="crawl_depth" value="50" style="width:80px"></div>
          <div><label for="sch-loc">Locality</label><br>
            <input id="sch-loc" name="locality" value="US" style="width:80px"></div>
          <div><label for="sch-pages">Max pages (0 = unlimited)</label><br>
            <input id="sch-pages" type="number" name="max_pages" value="200" min="0" style="width:90px"></div>
          <div><label for="sch-queries">Max queries (0 = unlimited)</label><br>
            <input id="sch-queries" type="number" name="max_search_queries" value="120" min="0" style="width:90px"></div>
        </div>
        <div class="inline">
          <div><label for="sch-sxng">SearXNG base URL</label><br>
            <input id="sch-sxng" name="searxng_base_url" placeholder="http://localhost:8080" style="min-width:200px"></div>
          <div><label for="sch-corpus">Local corpus dir</label><br>
            <input id="sch-corpus" name="corpus_dir" placeholder="./corpus/ground-truth" style="min-width:180px"></div>
        </div>
        <div class="inline">
          <label style="display:flex;gap:6px;align-items:center;color:var(--m3-on-surface-variant)">
            <input type="checkbox" name="prefer_searxng"> Prefer SearXNG (if URL set)</label>
          <label style="display:flex;gap:6px;align-items:center;color:var(--m3-on-surface-variant)">
            <input type="checkbox" name="auto_threshold" checked> Auto-calibrate thresholds</label>
        </div>
        <button>Save schedule</button>
      </form>
    </section>
    """
    return _page("Schedules", body, "schedules")


def create_app() -> Flask:
    import os as _os
    _tpl = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)),
                       'web_templates')
    _st = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)),
                      'static')
    app = Flask(__name__, template_folder=_tpl if _os.path.isdir(_tpl) else None,
                static_folder=_st if _os.path.isdir(_st) else None)
    try:
        from .security import rate_limited as _rl, check_api_key as _auth
    except Exception:
        _rl = None; _auth = None

    @app.route("/manifest.webmanifest")
    def pwa_manifest():
        p = _os.path.join(_st, "manifest.webmanifest")
        if not _os.path.exists(p):
            return Response("{}", status=404, mimetype="application/manifest+json")
        resp = Response(open(p, encoding="utf-8").read(),
                        mimetype="application/manifest+json")
        resp.headers["Cache-Control"] = "public, max-age=3600"
        return resp

    @app.route("/sw.js")
    def service_worker():
        p = _os.path.join(_st, "sw.js")
        if not _os.path.exists(p):
            return Response("", status=404, mimetype="application/javascript")
        content = open(p, encoding="utf-8").read()
        resp = Response(content, mimetype="application/javascript")
        import hashlib as _hl
        resp.headers["ETag"] = '"' + _hl.sha1(content.encode("utf-8")).hexdigest()[:16] + '"'
        resp.headers["Cache-Control"] = "no-cache"
        resp.headers["Service-Worker-Allowed"] = "/"
        return resp

    @app.route("/health")
    def health():
        """Lightweight liveness probe  -  5 lines, zero model loads.

        Render / K8s hit this every 10s. Must never import torch,
        transformers, sentence-transformers, pandas or reportlab.
        """
        return Response(json.dumps({"ok": True, "service": "sovra"}),
                        mimetype="application/json")

    @app.route("/robots.txt")
    def robots():
        return Response("User-agent: *\nAllow: /\n",
                        mimetype="text/plain")

    @app.route("/")
    def index():
        return _read_index()

    @app.route("/jobs/<job>")
    def job_deeplink(job: str):
        """Pasteable link: restores the working step and (for done jobs) the verdict."""
        return _read_index(job)

    @app.route("/api/jobs")
    def api_jobs():
        rows = []
        with JOBS_LOCK:
            ids = list(JOBS)
        jobs_dir = os.path.join(WEB_OUTPUT, "jobs")
        if os.path.isdir(jobs_dir):
            ids += [d for d in os.listdir(jobs_dir)
                    if os.path.exists(os.path.join(jobs_dir, d, "report.json"))]
        if _USE_JOB_STORE:
            try:
                con = sqlite3.connect(_jobs_store.db_path(WEB_OUTPUT))
                ids = list(dict.fromkeys(ids + [r[0] for r in con.execute("SELECT job_id FROM jobs")]))
                con.close()
            except Exception:  # noqa: BLE001
                pass
        for jid in ids:
            with JOBS_LOCK:
                j = dict(JOBS.get(jid) or {})
            if not j and _USE_JOB_STORE:
                try:
                    j = _jobs_store.get(jid) or {}
                except Exception:  # noqa: BLE001
                    j = {}
            data = _load_job_data(jid) or {}
            cfg = (data.get("meta") or {}).get("config") or {}
            status = j.get("status") or ("done" if data else "unknown")
            duration = " - "
            try:
                t0 = datetime.strptime(jid[:15], "%Y%m%d-%H%M%S").replace(tzinfo=timezone.utc)
                stamp = str((data.get("meta") or {}).get("generated_at") or "").replace("Z", "+00:00")
                t1 = datetime.fromisoformat(stamp)
                if t1.tzinfo is None:
                    t1 = t1.replace(tzinfo=timezone.utc)
                secs = max(0, int((t1 - t0).total_seconds()))
                duration = f"{secs // 60}m {secs % 60:02d}s"
            except Exception:  # noqa: BLE001
                pass
            rows.append({
                "job": jid, "status": status,
                "progress": j.get("progress", 100 if status == "done" else 0),
                "stage": j.get("stage", "Complete" if status == "done" else ""),
                "error": j.get("error", ""), "brand": cfg.get("target_brand", ""),
                "created": jid[:8], "duration": duration,
            })
        rows.sort(key=lambda r: r["job"], reverse=True)
        return Response(json.dumps({"jobs": rows}), mimetype="application/json")

    @app.route("/jobs", methods=["GET"])
    def jobs_board():
        rows = json.loads(api_jobs().get_data(as_text=True))["jobs"]
        trs = ""
        for r in rows:
            status = r["status"]
            label = {"done": "DONE", "running": "RUNNING", "queued": "QUEUED",
                     "error": "FAILED", "cancelled": "CANCELLED"}.get(status, status.upper())
            cls = {"done": "done", "running": "running", "queued": "queued",
                   "error": "error", "cancelled": "cancelled"}.get(status, "")
            actions = [f"<a href='/jobs/{r['job']}'>open</a>"]
            if status == "queued":
                actions.append(f"<button type='button' data-cancel-job='{r['job']}'>cancel</button>")
            if status in ("error", "cancelled", "done"):
                actions.append(f"<button type='button' data-retry-job='{r['job']}'>retry</button>")
            if status == "done":
                actions.append(f"<a href='/files/{r['job']}/dashboard.html' target='_blank'>dashboard</a>")
            trs += (
                f"<tr><td><a href='/jobs/{r['job']}'>{r['job']}</a></td>"
                f"<td>{_html_escape(str(r['brand'] or ' - '))}</td>"
                f"<td><span class='job-status {cls}'>{label}</span></td>"
                f"<td><span class='mini-bar'><i style='width:{int(r['progress'] or 0)}%'></i></span> "
                f"<span class='num'>{int(r['progress'] or 0)}%</span></td>"
                f"<td>{_html_escape(str(r['stage'] or ' - '))}</td>"
                f"<td class='num'>{r['created']}</td>"
                f"<td class='num'>{_html_escape(str(r.get('duration') or ' - '))}</td>"
                f"<td><span class='log-tail'>{_html_escape(str(r['error'] or ''))}</span></td>"
                f"<td><div class='job-actions'>{''.join(actions)}</div></td></tr>"
            )
        if not trs:
            trs = ("<tr><td colspan='9' class='muted'>No jobs queued yet. "
                   "<a href='/'>Run an audit</a> or "
                   "<form method='post' action='/demo-run' style='display:inline'>"
                   "<button type='submit' class='job-actions'>Run the offline demo</button></form>.</td></tr>")
        body = f"""
        <div class="page-head"><div><p class="muted" style="margin:0 0 6px;font-weight:600;letter-spacing:.04em;text-transform:uppercase;font-size:12px;">Operations</p><h2>Jobs</h2><p>Track audit execution, review outcomes, and reopen evidence reports. Every job is persistent and shareable.</p></div><div><a class="m3-btn" href="/">New audit</a></div></div>
        <p class="muted">Every queued, running, failed and completed audit in one place.
        Open a job to restore its working step; paste that URL into Slack to share a
        read-only view of a finished report.</p>
        <div class="m3-table-wrap"><table class="m3-table"><thead><tr>
          <th scope="col">Job</th><th scope="col">Brand</th><th scope="col">State</th>
          <th scope="col">Progress</th><th scope="col">Phase</th><th scope="col">Created</th>
          <th scope="col">Duration</th><th scope="col">Error / log tail</th><th scope="col">Actions</th>
        </tr></thead><tbody>{trs}</tbody></table></div>
        """
        return _page("Jobs", body, "jobs")

    @app.route("/stream/<job>")
    def stream(job: str):
        """Server-Sent Events: real phase markers + incremental log lines + 45s keep-alive."""
        def generate():
            cursor = 0
            idle = 0
            while True:
                with JOBS_LOCK:
                    j = JOBS.get(job)
                    snap = dict(j) if j else None
                    lines = list(j["logs"]) if j else []
                if not snap and _USE_JOB_STORE:
                    try:
                        snap = _jobs_store.get(job)
                        lines = list((snap or {}).get("logs", []))
                    except Exception:  # noqa: BLE001
                        pass
                if not snap:
                    if _load_job_data(job) is not None:
                        yield ("data: " + json.dumps({"status": "done", "progress": 100,
                               "stage": "Complete", "error": "", "logs": [], "log_count": 0}) + "\n\n")
                        return
                    yield ": waiting for job\n\n"
                    idle += 1
                    if idle > 60:
                        return
                    time.sleep(1)
                    continue
                new = lines[cursor:]
                cursor = len(lines)
                idle = 0
                payload = {
                    "status": snap.get("status", "queued"), "progress": snap.get("progress", 0),
                    "stage": snap.get("stage", ""), "error": snap.get("error", ""),
                    "logs": new, "log_count": cursor,
                }
                yield "data: " + json.dumps(payload) + "\n\n"
                if payload["status"] in ("done", "error", "cancelled"):
                    return
                time.sleep(1)
        return Response(generate(), mimetype="text/event-stream",
                        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    @app.route("/jobs/<job>/cancel", methods=["POST"])
    def cancel_job(job: str):
        with JOBS_LOCK:
            j = JOBS.get(job)
            if not j:
                return Response(json.dumps({"error": "job not found"}), status=404, mimetype="application/json")
            if j["status"] != "queued":
                return Response(json.dumps({"error": "only queued jobs can be cancelled; running audits cannot be stopped mid-flight"}),
                                status=409, mimetype="application/json")
            j["status"] = "cancelled"
            j["error"] = "Cancelled by operator"
            j["stage"] = "Cancelled"
        _persist_snapshot(job, j, force=True)
        return Response(json.dumps({"status": "cancelled"}), mimetype="application/json")

    @app.route("/jobs/<job>/retry", methods=["POST"])
    def retry_job(job: str):
        with JOBS_LOCK:
            j = JOBS.get(job)
            profile = dict(j.get("profile") or {}) if j else None
        if j and _USE_JOB_STORE and not profile:
            try:
                stored = _jobs_store.get(job) or {}
                profile = stored.get("profile")
            except Exception:  # noqa: BLE001
                pass
        if not profile:
            return Response(json.dumps({"error": "original profile unavailable after restart"}),
                            status=404, mimetype="application/json")
        try:
            new_id = _start_run(profile)
        except Exception as exc:  # noqa: BLE001
            return Response(json.dumps({"error": str(exc)}), status=400, mimetype="application/json")
        return Response(json.dumps({"job": new_id}), mimetype="application/json")

    @app.route("/settings", methods=["GET", "POST"])
    def settings_page():
        saved = False
        if request.method == "POST":
            values = {k: (request.form.get(k) or "").strip() for k in _SETTINGS_DEFAULTS
                      if k != "rate_limit_per_min"}
            values["rate_limit_per_min"] = _parse_int(request.form.get("rate_limit_per_min"), 60)
            save_settings(values)
            saved = True
        s = load_settings()
        def badge(key):
            return ('<span class="set-badge on">SET</span>' if str(s.get(key) or "").strip()
                    else '<span class="set-badge off">NOT SET</span>')
        def field(key, label, kind="text", hint=""):
            return (f'<label for="set-{key}">{label}{badge(key)}</label>'
                    f'<input id="set-{key}" name="{key}" type="{kind}" value="{_html_escape(str(s.get(key) or ""))}" '
                    f'class="m3-input" autocomplete="off">'
                    + (f'<p class="hint">{hint}</p>' if hint else ""))
        body = f"""
        <div class="page-head"><div><p class="muted" style="margin:0 0 6px;font-weight:600;letter-spacing:.04em;text-transform:uppercase;font-size:12px;">Workspace</p><h2>Settings &amp; integrations</h2><p>Manage connections, runtime defaults, and operational controls. Secrets are stored locally and masked in the UI.</p></div></div>
        <p class="muted">Managed locally in <code>web_output/ui_settings.json</code>  -  no server-side YAML editing.
        Secrets stay on this machine; do not use a public deployment without an API key.</p>
        {'<p class="status-tag status-strength">Settings saved.</p>' if saved else ''}
        <form method="post" action="/settings" class="set-grid">
          <div class="set-card"><h3>Search &amp; retrieval</h3>
            <p class="hint">Feeds the harvester defaults for every new audit.</p>
            {field('searxng_base_url','SearXNG base URL',hint='Used when the harvester is SearXNG or "prefer SearXNG" is on.')}
            {field('gsc_credentials','GSC credentials path',hint='Google Search Console evidence source; stored locally, never sent off-box.')}
            {field('ga4_property','GA4 property ID',hint='GA4 LLM-referral attribution.')}
          </div>
          <div class="set-card"><h3>Models &amp; LLM</h3>
            <p class="hint">Used as defaults when a form field is left blank.</p>
            {field('ollama_base_url','Ollama base URL',hint='Local LLM endpoint for briefs and recommendations.')}
          </div>
          <div class="set-card"><h3>Workspace &amp; delivery</h3>
            <p class="hint">Slack is live: a notification is posted when each job finishes.</p>
            {field('slack_webhook','Slack webhook URL',kind='url',hint='https://hooks.slack.com/...  -  notifications on completion.')}
            {field('tenant','Tenant / workspace label',hint='Shown on shared report links.')}
            {field('rate_limit_per_min','Rate limit (requests / minute)',kind='number',hint='Per-IP limit for /run.')}
          </div>
          <div class="set-card"><h3>Access control</h3>
            <p class="hint">Equivalent to RAGEVDA_API_KEY, settable from the UI.</p>
            {field('api_key','API key',kind='password',hint='When set, /run requires X-API-Key + CSRF token.')}
          </div>
          <div style="grid-column:1/-1"><button class="m3-btn" type="submit">Save settings</button></div>
        </form>
        """
        return _page("Settings", body, "settings")

    @app.route("/demo")
    def sample_demo():
        path = os.path.join(ROOT, "ragevda_output_offline_demo", "dashboard.html")
        if not os.path.exists(path):
            return _page("Sample audit", "<div class='empty-state'><h2>Sample not built yet</h2>"
                         "<p>Run <code>make demo</code> to generate it.</p></div>")
        with open(path, encoding="utf-8") as fh:
            return Response(fh.read(), mimetype="text/html")

    @app.route("/demo-run", methods=["POST"])
    def demo_run():
        profile = {
            "target_brand": "Northwind Traders",
            "industry_topics": ["artisan coffee subscriptions", "cold brew brewing guides"],
            "competitor_entities": ["Acme Roasters", "Globex Coffee"],
            "harvester": "file", "crawl_depth": 10, "max_pages": 10,
            "embedding_model": "sentence-transformers/all-MiniLM-L6-v2",
            "corpus_files": "\n".join(
                os.path.join("examples", "offline_demo", "corpus", f"doc{i:02d}.md")
                for i in range(1, 11)),
            "synthetic_query_count": 4, "top_k_retrieval": 3,
        }
        try:
            job = _start_run(profile)
        except Exception as exc:  # noqa: BLE001
            return Response(json.dumps({"error": str(exc)}), status=400, mimetype="application/json")
        return redirect("/jobs/" + job)

    @app.route("/run", methods=["POST"])
    def run_audit():
        from flask import request as _rq
        try:
            from .security import rate_limited as _rl2, check_api_key as _auth2, \
                check_csrf as _csrf, api_key_configured as _akc
            ip = (_rq.remote_addr or 'local')
            _cfg = load_settings()
            if _rl2(ip, limit=_parse_int(_cfg.get("rate_limit_per_min"), 60)):
                return Response(json.dumps({"error": "rate limited"}),
                                status=429, mimetype="application/json")
            if _akc(_cfg.get("api_key", "")):
                key = (_rq.headers.get('X-API-Key', '') or _rq.form.get('api_key', ''))
                if not _auth2(key, _cfg.get("api_key", "")):
                    return Response(json.dumps({"error": "unauthorized"}),
                                    status=401, mimetype="application/json")
                if not _csrf(_rq.cookies.get('csrf', ''), _rq.headers.get('X-CSRF-Token', '')):
                    return Response(json.dumps({"error": "csrf mismatch"}),
                                    status=403, mimetype="application/json")
        except Exception:
            pass
        form = request.form
        _cfg = load_settings()
        profile = {
            "target_brand": form.get("target_brand"),
            "industry_topics": [t.strip() for t in
                                form.get("industry_topics", "").replace("\n", ",").split(",") if t.strip()],
            "competitor_entities": [c.strip() for c in
                                    form.get("competitor_entities", "").replace("\n", ",").split(",") if c.strip()],
            "crawl_depth": _parse_int(form.get("crawl_depth"), 50),
            "locality": form.get("locality") or "",
            "harvester": form.get("harvester") or "multi",
            "prefer_searxng": _parse_bool(form.get("prefer_searxng"), False),
            "searxng_base_url": form.get("searxng_base_url") or _cfg.get("searxng_base_url", ""),
            "corpus_dir": form.get("corpus_dir") or "",
            "embedding_model": form.get("embedding_model") or "nomic-ai/nomic-embed-text-v1.5",
            "spacy_model": form.get("spacy_model") or "en_core_web_sm",
            "auto_threshold": _parse_bool(form.get("auto_threshold"), True),
            "high_relevance_threshold": _parse_float(form.get("high_relevance_threshold"), 0.70),
            "search_intent": form.get("search_intent") or "informational",
            "engine_matrix": form.get("engine_matrix") or "Google AI Overviews, Google AI Mode, ChatGPT, Gemini, Claude, Perplexity, Bing AI Mode, Grok, Meta AI, DeepSeek",
            "ontology_aliases": form.get("ontology_aliases") or "",
            "entity_weighting": form.get("entity_weighting") or "",
            "query_templates": form.get("query_templates") or "",
            "corpus_files": form.get("corpus_files") or "",
            "serp_footprints": form.get("serp_footprints") or "",
            "content_feeds": form.get("content_feeds") or "",
            "chunk_tokens": _parse_int(form.get("chunk_tokens"), 512),
            "chunk_overlap_tokens": _parse_int(form.get("chunk_overlap_tokens"), 64),
            "target_entity_density": _parse_float(form.get("target_entity_density"), 0.015),
            "top_k_retrieval": _parse_int(form.get("top_k_retrieval"), 5),
            "synthetic_query_count": _parse_int(form.get("synthetic_query_count"), 12),
            "max_pages": _parse_int(form.get("max_pages"), 200),
            "max_search_queries": _parse_int(form.get("max_search_queries"), 120),
            "ollama_base_url": form.get("ollama_base_url") or _cfg.get("ollama_base_url", ""),
            "ollama_model": form.get("ollama_model") or "llama3",
        }
        try:
            job_id = _start_run(profile)
        except Exception as exc:
            return Response(json.dumps({"error": f"Config error: {exc}"}),
                            status=400, mimetype="application/json")
        return Response(json.dumps({"job": job_id}), mimetype="application/json")

    @app.route("/status/<job>")
    def status(job: str):
        with JOBS_LOCK:
            j = JOBS.get(job)
            snap = dict(j) if j else None
            logs = list(j["logs"]) if j else []
        if not snap and _USE_JOB_STORE:
            try:
                snap = _jobs_store.get(job)
                logs = (snap.get("logs", []) if snap else [])
            except Exception:
                pass
        if not snap:
            return Response(json.dumps({"status": "not_found"}), mimetype="application/json")
        _persist_snapshot(job, snap)
        since = _parse_int(request.args.get("since"), 0)
        return Response(json.dumps({
            "status": snap["status"],
            "progress": snap["progress"],
            "stage": snap["stage"],
            "logs": logs[since:] if since else logs,
            "log_count": len(logs),
            "error": snap.get("error", ""),
        }), mimetype="application/json")

    @app.route("/api/probe", methods=["POST"])
    def api_probe():
        """Auto-detect brand / topics / competitors / locality from a URL or
        brand name entered in field 1. Returns a pre-fill dict keyed by form
        input names so the browser can populate every field.
        """
        data = request.get_json(silent=True) or {}
        query = (data.get("query") or data.get("target_brand") or "").strip()
        if not query:
            return Response(json.dumps({"error": "Enter a brand or URL first."}),
                            status=400, mimetype="application/json")
        try:
            from .analysis.auto_probe import probe

            result = probe(query)
        except Exception as exc:  # noqa: BLE001
            logger.exception("probe failed")
            return Response(json.dumps({"error": str(exc)}),
                            status=500, mimetype="application/json")
        if not result:
            return Response(json.dumps({"error": "Could not detect anything."}),
                            status=422, mimetype="application/json")
        return Response(json.dumps(result), mimetype="application/json")

    @app.route("/api/verify/<job>")
    def api_verify(job: str):
        """Return the full real-time verification breakdown for a finished audit.

        Exposes every sub-score (models, harvest, support, provenance, live),
        freshness grade, poisoning signals, and model identity so an operator
        can audit trust in the results programmatically (no black box).
        """
        data = _load_job_data(job)
        if data is None:
            return Response(json.dumps({"error": "job not found or not finished"}),
                            mimetype="application/json", status=404)
        meta = data.get("meta", {}) or {}
        di = meta.get("data_integrity", {}) or {}
        fs = di.get("freshness_summary", {}) or {}
        adv = data.get("advanced", {}) or {}
        pois = (adv.get("poisoning") or {})
        response = {
            "job_id": job,
            "verification_score": di.get("verification_score"),
            "verified": di.get("verified"),
            "sub_scores": {
                "models_real": di.get("models_real_score"),
                "harvest_ok": di.get("harvest_ok_score"),
                "support": di.get("support_score"),
                "provenance": di.get("provenance_score"),
                "live": di.get("live_score"),
            },
            "models": {
                "embedding_kind": di.get("embedding_kind"),
                "embedding_model": di.get("embedding_model"),
                "ner_kind": di.get("ner_kind"),
                "ner_model": di.get("ner_model"),
                "sentiment_model": di.get("sentiment_model"),
                "models_real": di.get("models_real"),
            },
            "harvest": {
                "harvest_ok": di.get("harvest_ok"),
                "harvested_docs": di.get("harvested_docs"),
                "dedup_removed": di.get("dedup_removed"),
                "entities_with_mentions": di.get("entities_with_mentions"),
                "entities_total": di.get("entities_total"),
                "support_fraction": di.get("support_fraction"),
                "provenance_complete": di.get("provenance_complete"),
            },
            "freshness": {
                "grade": fs.get("freshness_grade"),
                "composite": fs.get("freshness_composite"),
                "live_pct": fs.get("live_pct"),
                "fresh_pct": fs.get("fresh_pct"),
                "stale_pct": fs.get("stale_pct"),
                "median_age_days": fs.get("median_age_days"),
                "p90_age_days": fs.get("p90_age_days"),
                "p95_age_days": fs.get("p95_age_days"),
                "validated_at": fs.get("validated_at"),
            },
            "poisoning": {
                "brand_status": pois.get("brand_poisoning_status"),
                "brand_machine_score": pois.get("brand_machine_score"),
                "brand_repetition_score": pois.get("brand_repetition_score"),
                "brand_generated_phrase_hits": pois.get("brand_generated_phrase_hits"),
                "toxic_source_count": pois.get("toxic_source_count"),
                "total_sources": pois.get("total_sources"),
            },
        }
        return Response(json.dumps(response, indent=2), mimetype="application/json")

    @app.route("/files/<job>/<path:filename>")
    def files(job: str, filename: str):
        job_dir = os.path.join(WEB_OUTPUT, "jobs", job)
        if filename in ("bundle.zip", "all.zip"):
            if not os.path.isdir(job_dir):
                return Response("Job not found", status=404)
            import io
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
                for root, _dirs, names in os.walk(job_dir):
                    for name in names:
                        p = os.path.join(root, name)
                        if name == "corpus.duckdb":
                            continue
                        zf.write(p, os.path.relpath(p, job_dir))
            return Response(buf.getvalue(), mimetype="application/zip", headers={
                "Content-Disposition": f'attachment; filename="sovra-{job}-bundle.zip"'})
        # Lazily build the enterprise PDF on first request, then serve it.
        # A cached PDF older than the generator module itself is stale by
        # definition, so it is rebuilt automatically  -  code updates can never
        # leave users downloading yesterday's layout.
        if filename == "report.pdf":
            pdf_path = os.path.join(job_dir, "report.pdf")
            try:
                gen_mtime = os.path.getmtime(os.path.join(
                    os.path.dirname(os.path.abspath(__file__)),
                    "reporting", "pdf_report.py"))
            except OSError:
                gen_mtime = 0
            stale = (not os.path.exists(pdf_path) or
                     os.path.getmtime(pdf_path) < gen_mtime)
            if stale:
                data = _load_job_data(job)
                if data is not None:
                    try:
                        from .reporting.pdf_report import render_report_pdf
                        render_report_pdf(data, job, pdf_path)
                    except Exception as exc:  # noqa: BLE001
                        logger.exception("PDF generation failed")
                        return Response(f"PDF generation failed: {exc}", status=500)
        return send_from_directory(job_dir, filename)

    @app.route("/page/features/<job>")
    def page_features(job: str):
        data = _load_job_data(job)
        if data is None:
            return Response("<p class='muted'>Job not found.</p>", mimetype="text/html")
        return Response(_lazy_narrative().features_html(data, job), mimetype="text/html")

    @app.route("/page/analysis/<job>")
    def page_analysis(job: str):
        """Full single-page Step-2 analysis: methodology + all 10 engines,
        rendered together with no further clicks."""
        data = _load_job_data(job)
        if data is None:
            return Response("<p class='muted'>Job not found.</p>", mimetype="text/html")
        body = _lazy_deep().render_all(job, data)
        return Response(body, mimetype="text/html")

    @app.route("/page/section/<job>/<feature>")
    def page_section(job: str, feature: str):
        """Lazy-loaded body of one engine section (no shell, no other engines)."""
        data = _load_job_data(job)
        if data is None:
            return Response("<p class='muted'>Job not found.</p>", mimetype="text/html")
        full = _lazy_deep().render_deep(job, feature, data)
        return Response(_lazy_deep()._extract_body(full), mimetype="text/html")

    @app.route("/page/deep/<job>/<feature>")
    def page_deep(job: str, feature: str):
        data = _load_job_data(job)
        if data is None:
            return Response("<p class='muted'>Job not found.</p>", mimetype="text/html")
        body = _lazy_deep().render_deep(job, feature, data)
        return Response(_page("Deep Analysis | " + feature.replace("_", " "),
            body + "<div style='margin-top:24px;text-align:center'>"
            f"<a href='/page/features/{job}' style='color:var(--m3-primary);font-weight:700'><- Back to Features Summary</a>"
            "</div>", "audit"), mimetype="text/html")

    @app.route("/page/outputs/<job>")
    def page_outputs(job: str):
        data = _load_job_data(job)
        if data is None:
            return Response("<p class='muted'>Job not found.</p>", mimetype="text/html")
        return Response(_lazy_narrative().outputs_html(data, job), mimetype="text/html")

    @app.route("/history")
    def history():
        brand = request.args.get("brand")
        old_id = request.args.get("old_id")
        new_id = request.args.get("new_id")
        return Response(render_history_page(brand, old_id, new_id),
                        mimetype="text/html")

    @app.route("/schedules", methods=["GET", "POST"])
    def schedules():
        if request.method == "POST":
            form = request.form
            topics = [t.strip() for t in
                      form.get("industry_topics", "").replace("\n", ",").split(",") if t.strip()]
            comps = [c.strip() for c in
                     form.get("competitor_entities", "").replace("\n", ",").split(",") if c.strip()]
            try:
                interval = int(form.get("interval_value") or 360)
            except ValueError:
                interval = 360
            unit = form.get("interval_unit") or "min"
            interval *= {"min": 1, "hour": 60, "day": 1440}.get(unit, 1)
            sid = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S") + uuid.uuid4().hex[:4]
            sched = Schedule(
                id=sid,
                name=form.get("name") or form.get("target_brand") or "schedule",
                brand=form.get("target_brand", "").strip(),
                topics=topics,
                competitors=comps,
                interval_minutes=interval,
                depth=int(form.get("crawl_depth") or 50),
                locality=form.get("locality") or None,
                harvester=form.get("harvester") or "multi",
                prefer_searxng=_parse_bool(form.get("prefer_searxng"), False),
                searxng_base_url=form.get("searxng_base_url") or None,
                search_intent=form.get("search_intent") or "informational",
                chunk_tokens=int(form.get("chunk_tokens") or 512),
                chunk_overlap_tokens=int(form.get("chunk_overlap_tokens") or 64),
                engine_matrix=[e.strip() for e in (form.get("engine_matrix") or
                    "Google AI Overviews, Google AI Mode, ChatGPT, Gemini, Claude, Perplexity, Bing AI Mode, Grok, Meta AI, DeepSeek").split(",") if e.strip()],
                corpus_dir=form.get("corpus_dir") or None,
                embedding_model=form.get("embedding_model") or "nomic-ai/nomic-embed-text-v1.5",
                spacy_model="en_core_web_sm",
                auto_threshold=_parse_bool(form.get("auto_threshold"), True),
                high_relevance_threshold=0.70,
                max_pages=_parse_int(form.get("max_pages"), 200),
                max_search_queries=_parse_int(form.get("max_search_queries"), 120),
            )
            SCHEDULER.add(sched)
            return redirect("/schedules")
        delete = request.args.get("delete")
        if delete:
            sched = SCHEDULER.get(delete)
            if not sched:
                return redirect("/schedules")
            return Response(_page("Confirm deletion", f"""
              <div class="empty-state"><h2>Delete schedule: {_html_escape(sched.name)}?</h2>
              <p>This stops the repeating audit. You can undo for 10 seconds after deleting.</p>
              <div class="empty-actions">
                <form method="post" action="/schedules/delete"><input type="hidden" name="id" value="{delete}">
                  <button class="m3-btn" type="submit">Delete schedule</button></form>
                <a class="m3-btn outlined" href="/schedules">Cancel</a>
              </div></div>""", "schedules"), mimetype="text/html")
        return Response(render_schedules_page(), mimetype="text/html")

    @app.route("/schedules/delete", methods=["POST"])
    def schedules_delete():
        sid = request.form.get("id", "")
        sched = SCHEDULER.get(sid)
        if sched:
            _PENDING_DELETES[sid] = sched
            SCHEDULER.remove(sid)
        return redirect("/schedules")

    @app.route("/schedules/undo", methods=["POST"])
    def schedules_undo():
        sid = request.form.get("id", "")
        sched = _PENDING_DELETES.pop(sid, None)
        if sched:
            SCHEDULER.add(sched)
        return Response(json.dumps({"restored": bool(sched)}), mimetype="application/json")

    # Start the background scheduler (fires due repeating audits).
    SCHEDULER.start(_start_run)

    return app


def _worker(job_id: str, cfg) -> None:
    with JOBS_LOCK:
        j = JOBS[job_id]
    handler = _JobLogHandler(job_id)
    handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
    rag_logger = logging.getLogger("ragevda")
    # get_logger() sets propagate=False on child loggers; re-enable it across
    # the ragevda namespace so all pipeline logs reach our capture handler.
    for name in list(logging.Logger.manager.loggerDict):
        if name == "ragevda" or name.startswith("ragevda."):
            logging.getLogger(name).propagate = True
    rag_logger.addHandler(handler)
    rag_logger.setLevel(logging.INFO)
    import time as _time
    _stop_hb = threading.Event()

    def _heartbeat() -> None:
        # Watchdog: if a CPU/network phase goes silent (large embedding batch,
        # sentiment model download, rate-limited harvest), emit a heartbeat log
        # every 45s so the progress bar / console visibly prove the job is
        # alive instead of looking "stopped at X%".
        _t0 = _time.time()
        while not _stop_hb.wait(45):
            with JOBS_LOCK:
                jj = JOBS.get(job_id)
                if not jj or jj.get("status") in ("done", "error"):
                    return
                stage = jj.get("stage", "working")
                elapsed = int(_time.time() - _t0)
            rag_logger.info("still working: %s (%ss elapsed)", stage, elapsed)

    _hb = threading.Thread(target=_heartbeat, daemon=True)
    _hb.start()
    try:
        from .orchestrator import run

        # Pipeline modules (and their loggers) are imported above; they were
        # created with propagate=False by utils.get_logger. Re-enable
        # propagation across the ragevda namespace so all logs reach our
        # capture handler.
        for name in list(logging.Logger.manager.loggerDict):
            if name == "ragevda" or name.startswith("ragevda."):
                logging.getLogger(name).propagate = True

        run(cfg)
        with JOBS_LOCK:
            j["logs"].append("Audit complete.")
            j["progress"] = 100
            j["stage"] = "Complete"
            j["status"] = "done"
        _persist_snapshot(job_id, j, force=True)
        _notify_slack(job_id, "done")
    except Exception as exc:  # noqa: BLE001
        logger.exception("audit failed")
        with JOBS_LOCK:
            j["logs"].append("ERROR: " + str(exc))
            j["error"] = str(exc)
            j["status"] = "error"
        _persist_snapshot(job_id, j, force=True)
        _notify_slack(job_id, "failed")
    finally:
        _stop_hb.set()
        rag_logger.removeHandler(handler)


def run_app(host: str = "127.0.0.1", port: int = 8765) -> None:
    app = create_app()
    app.run(host=host, port=port, threaded=True, use_reloader=False)


if __name__ == "__main__":
    run_app()
