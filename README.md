# SOVRA

**SOVRA  -  Know your share of voice before the answer is written.**

![CI](https://github.com/dipakjad1993/SOVRA/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License: MIT](https://img.shields.io/badge/License-MIT-green)
![Local-only](https://img.shields.io/badge/LLM-100%25%20local-orange)
![Version](https://img.shields.io/badge/version-3.0.0-black)
![Report schema](https://img.shields.io/badge/schema-3.1.0-purple)

> **A zero-cost, fully-local share-of-voice intelligence engine that decodes how modern AI search engines  -  ChatGPT, Gemini, Claude, Perplexity, Bing AI Mode, Grok, Meta AI, DeepSeek, Google AI Overviews, Google AI Mode  -  semantically perceive your brand versus competitors inside a retrieval-augmented generation (RAG) corpus. Then it tells you exactly what to publish to change that perception.**
>
> No OpenAI / Ahrefs / Semrush / BrightEdge keys. No data leaves your machine. Every number is backed by a real URL, content hash and fetch latency. App version: **3.0.0** | report `schema_version`: **3.1.0**.
>
> **No-wait sample:** `docs/sample_dashboard/` is a static redacted report you can open locally with no server; it is published to gh-pages by `tools/publish_sample.py`. See `docs/SAMPLE_DASHBOARD.md`. Tour storyboard: `docs/TOUR.md`.

| 2026 headline | SOVRA answer |
|---|---|
| AI Overviews on **54.8%** of US desktop searches (Comscore Q3 2026; 61.43% in DataForSEO's 137.9M answers) | Engine-indexed visibility, not a single Google rank |
| Unlinked mentions **r~0.66-0.71** vs backlinks **r~0.22**; YouTube **r~0.737** (Ahrefs Brand Radar, 75k brands) | Signal ROI ledger + three SoV ledgers + video briefs |
| Only **15.2%** of AI categories have a clear owner, but owners hold #1 in **90.4%** of MoM comparisons (Semrush Jul 2026) | Category-ownership probability from drift history |
| Organic↔AIO source Jaccard **0.11-0.18**, 53% of AIO citations outside the organic top-10 | Per-engine overlap matrix computed from your run |
| **27.3%** of ChatGPT answers citation-free (DataForSEO); **0%** Reddit citations via APIs vs **44%** in Google AI Mode web UI (Lee 2026) | Mention/citation/linked ledgers + explicit channel caveats |

## Contents

* [Why SOVRA](#why-sovra)
* [Why it exists](#why-it-exists)
* [Proof, not promises](#proof-not-promises)
* [Why not a black-box SaaS?](#why-not-a-black-box-saas)
* [What's new in 3.0.0](#whats-new-in-300)
* [2026 GEO evidence layer (schema 3.1.0)](#2026-geo-evidence-layer-schema-310)
* [Installation](#installation)
* [Quick start (CLI)](#quick-start-cli)
* [Web UI](#web-ui)
* [Operator console (2026 UI)](#operator-console-2026-ui)
* [Enterprise API](#enterprise-api)
* [Python API](#python-api)
* [Inputs](#inputs)
* [Features](#features)
* [Key metrics](#key-metrics)
* [Outputs](#outputs)
* [Deploy (LITE vs FULL)](#deploy-lite-vs-full)
* [Docs](#docs)
* [Troubleshooting](#troubleshooting)
* [Responsible use](#responsible-use)
* [Roadmap / Contributing / Author / License](#roadmap--contributing--author--license)

## Why SOVRA

Share of voice in an AI answer is decided before anyone clicks. Three questions matter:

1. **Showing up**  -  is your brand retrieved at all for the topics you should own? Semantic vector proximity and RAG invisibility answer it.
2. **Standing out**  -  when you are retrieved, are you cited, unlinked, or merely present beside competitors? Citation gap and source share answer it.
3. **Losing ground**  -  is that footprint drifting away week over week? Drift trend, volatility and citation decay answer it.

SOVRA turns those three questions into auditable math from a local retrieval corpus  -  with a concrete publishing and outreach plan attached to every finding. No black-box score, no data leaving your machine.

> Built SOVRA: a local-first GEO intelligence engine that turns retrieval corpus, entity proximity, and citation gaps into share-of-voice, drift, and action  -  $0 API cost.

## Why it exists

AI search doesn't "look up" your site like a 2016 crawler. It embeds the query as a vector, retrieves the top-k corpus chunks closest to it (RAG), and composes an answer from them. **If your brand entity sits far from your industry topics in that vector space, you never get retrieved  -  no matter how many backlinks you have.**

The 2026 numbers make this urgent: AI Overviews appeared on **54.8% of US desktop searches in September 2026  -  double the 27.4% of a year earlier** (Comscore Q3 2026 AI Intelligence Report; DataForSEO's 137.9M-answer sample puts it at 61.43%), 53-62% of their citations come from pages *outside* the organic top-10, and unlinked brand mentions correlate with AI visibility at **r~0.66-0.71 versus r~0.22 for raw backlink count  -  with YouTube mentions the single strongest signal at r~0.737** (Ahrefs Brand Radar, 75,000 brands, Sept 2026).

SOVRA turns AI-SEO guessing into auditable math: it harvests the real pages defining your niche, embeds them with local models, and computes your brand's exact semantic distance from each topic and competitor  -  plus the concrete pitch list and publishing plan to close the gap.

## Proof, not promises

Genuine output from a live run (`web_output/jobs/20260830-094637-26b22b`): brand *The Guardian*, 125 documents after dedup, real local embeddings + NER + transformer sentiment.

| Entity | Proximity | Label | Highly-relevant docs | Mentions |
|---|---|---|---|---|
| The New York Times | **0.6487** | Moderate | 7 | 34 |
| The Guardian | 0.6012 | Moderate | 6 | **159** |
| BBC News | 0.6034 | Moderate | 3 | 12 |
| The Washington Post | 0.5902 | Moderate | 4 | 22 |

The Guardian is out-proximitized by NYT *despite 5x the mention volume*  -  the "high volume, sub-optimal vector placement" signal this tool is built to surface. Top evidence URLs, hashes and latencies ship with every run (`sources.csv` / `report.json`).

## Why not a black-box SaaS?

| | SOVRA 3.0.0 | Profound / Peec / Otterly-style SaaS | Semrush / Ahrefs |
|---|---|---|---|
| Cost | $0 local | ~$29-$25k/mo | ~$99-$499/mo |
| Data leaves machine | Never | Yes (black-box score) | Yes |
| Metric | Auditable vector math (proximity / invisibility / token-displacement) | Proprietary score | Ranks / backlinks |
| Provenance | Full DuckDB + hashes + latencies, reproducible offline | Not inspectable | Vendor trust |
| Volatility | Mean ± stdev + citation decay (`docs/VOLATILITY.md`) | Single-sample dashboard | n/a |
| Fix loop | `action_plan` + `wp_drafts/` + FactCheck fixes | Export CSV, good luck | Separate product |

## What's new in 3.0.0

* **SOVRA rebrand, everywhere**  -  new product name, `SV` logo glyph and tagline across UI, reports, briefs, prompts and Slack alerts; the Python import path stays `ragevda` for backward compatibility, and a new `sovra` package re-exports the public API.
* **2026 operator console**  -  decision-first form, one source of truth (`web_templates/index.html`, no embedded fallback), inline validation, real SSE progress, CmdK command palette, URL-deep-linkable jobs, persistent jobs board, compact density, inline glossary + per-field provenance, shareable ZIP/links, in-page heatmap/funnel/sparklines, Settings/Integrations UI, confirm + undo, and WCAG 2.2 AA gates. See [Operator console](#operator-console-2026-ui).
* **Two CLIs, one engine**  -  `sovra` (preferred) and legacy `ragevda` both point at the same entry point; single source of truth for version 3.0.0.
* **Bounded dependencies**  -  upper limits on heavy ML packages, pinned dev tools, and a `geo` extra for RAGAS-style gates.
* **Hardened containers**  -  no `build-essential` in the serving image, loopback-only port binding, non-root user, `/health` healthcheck, consistent offline Hugging Face setting, pinned SearXNG/Ollama images, and explicit resource limits.
* **New config surface**  -  opt-in `auth`, `tenancy`, `rate_limit`, `observed_answers`, `crawler_logs`, `entity_kg`, `mmm` and `share_of_source` keys in `config.example.yaml`.
* **llms.txt / MCP stay default-off**  -  P2 agent hygiene with zero direct ranking effect, not an SEO requirement.
* **Green `make verify`**  -  `python -m pytest tests/ --geo -q` (**95 passed**) + `ruff check ragevda sovra tests` + version **3.0.0** (`test_version_matches_release`, `make version-check`). `make test-ui` runs the Playwright + axe-core suite (**13 passed**) with a keyboard walkthrough, theme/density persistence across every page, WCAG 2.2 AA scans and per-surface visual snapshots; CI runs it on every push. `make typecheck` (`mypy`) exists; `pdf_report.py` `name-defined` are PEP-562 lazy-loading false-positives, but mypy is **not** fully clean. New UI regressions (`tests/test_ui_static.py`) are part of `make verify` and fail if the duplicate template, two brand names, native dialogs, emoji icons, silent truncation or hardcoded light-mode-breaking colours return.
* **Secrets never serialized**  -  `report.meta.config` uses `redacted_dict()` (`SECRET_CONFIG_FIELDS`); no keys echoed into `report.json`/attribution/logs; `gsc_credentials` path not echoed.
* **SSRF hardened**  -  `assert_url_allowed` re-validated on every retry + redirect hop; `ValueError` not swallowed; `robots_allowed(..., fail_closed=...)` / `RAGEVDA_ROBOTS_FAIL_CLOSED`; `post_slack_alert` `assert_url_allowed` + `webhook_allowlist` + `follow_redirects=False`.
* **Config validation wired**  -  `config_schema.validate_dict` called in `RunConfig.load`, filtered to dataclass fields; `answer_harvester`, `answer_repeats`, `eval_enabled`, `attribution_*` honored.
* **Reproducibility**  -  deterministic `answer://` `sha1(q)` ids (no `abs(hash(q))`); `answer_repeats` **1-10** (was capped 5); `PYTHONHASHSEED` recommended.
* **Correctness fixes**  -  `advanced.volatility` real samples from `ctx.doc_topic_max_sim` (was always `0.5/0/STABLE`); `entity_weighting` applied to weighted Vector SoV; `scheduler.engine_matrix` list (not comma-join); `eval_enabled`; `citation_reverse` reuses `ctx.embedder`; `ctx.vector_index`/`embedder` declared.
* **Drift**  -  no double-counted forecast; `drift_history_keep` pruning; `drift.prune`.
* **Sentiment**  -  label normalization (`positive`/`very positive`/`negative`/`very negative`, case-insensitive); model `tabularisai/multilingual-sentiment-analysis` (`method="transformer-sentiment"`); `require_real_models`.
* **Attribution (2026)**  -  GSC `attribution_window_days`/`attribution_start_date`/`attribution_end_date`, `searchAppearance`, **impressions + clicks + CTR** (no hardcoded `2026-08-01->09-15`, no "clicks unavailable"); AI Overviews + AI Mode + Discover; no query dimension in AI report (AI-Mode queries from regular Performance); `attribution_cadence`; GA4 `attribution_window_days`, `sku_tracking=false`; `post_slack_alert` hardened.
* **CLI/web consistency**  -  `prog="sovra"`, `sovra {version}`, `harvester=multi` everywhere, `answer_harvester`, embedding `nomic-ai/nomic-embed-text-v1.5`, `answer_repeats`, `entity_weighting`, `validate_dict`, `multi`; `meta.tool="SOVRA"`, `FastAPI="SOVRA"`.
* Full history: `CHANGELOG.md`.

## 2026 GEO evidence layer (schema 3.1.0)

Every report carries `"schema_version": "3.1.0"` (top-level + `meta`), guarded in CI by `tests/test_schema_version.py`. The 2026 modules are sourced, fail-open and never fabricate a signal:

| Module | What it measures | Evidence |
|---|---|---|
| `analysis/visibility.py` | Configurable `visibility_weights` (default `0.7` proximity / `0.3` leader-normalised mention share) + **three SoV ledgers** (mention / citation / linked) + `derived_from` | BuzzStream Jun 2026 (23.1% of mentions carry a domain citation); DataForSEO (27.3% ChatGPT answers citation-free) |
| `analysis/signal_roi.py` | Evidence-graded ROI table joined to your real run metrics, plus `top_levers` | Ahrefs Brand Radar, 75,000 brands, 3 Sep 2026 |
| `analysis/overlap.py` | Organic x engine and engine x engine Jaccard from `metadata.cited_urls`, with sample counts; fail-open without answer samples | Grossman et al. 2026, 11,500 queries (Jaccard 0.11-0.18) |
| `analysis/ownership.py` | Laplace-smoothed P(brand leads strongest competitor) from paired drift history + stability; `DriftStore.competitor_max_sov` with automatic DuckDB migration | Semrush Jul 2026 (15.2% owned; 90.4% MoM retention) |
| `analysis/channel_caveats.py` | Explicit API-vs-UI and Reddit scope warnings | Lee 2026, Zenodo 18679003 (0% API vs 44% AI Mode UI) |
| `analysis/freshness.py` | Scored `<30d` freshness gate (40% target, PASS/WATCH/FAIL) | ~3.2x citation boost for <30d sources (`docs/SCOPE_2026.md`) |
| `reporting/verdict.py` | Executive verdict with three ledgers + one-line `economic_outcome` | Joins visibility, ownership and signal ROI |
| `reporting/brief.py`, `reporting/action_plan.py` | Format directives (listicles, third-party corroboration), video/transcript briefs, peer-page reordering of off-page targets | Listicles 21.9% of AIO citations; 75.2% third-party corporate citations |

Performance and operator hardening: `ETag`/`Last-Modified` conditional GET cache (304 reuses cached body and skips extraction/embedding of unchanged pages), 32-band LSH near-duplicate index (replaces O(N²) shingle comparisons), PWA manifest + service worker (`/manifest.webmanifest`, `/sw.js`), and encrypted UI secrets at rest (`web_output/ui_settings.json` uses authenticated encryption via `SOVRA_SETTINGS_KEY` or a local `0600` key file). `crawler_logs.path` in config now drives the crawler analytics engine directly.

## Build & verification

```bash
make verify          # = test-geo + lint + version-check (3.0.0); must be green, no failed commits
make test            # python -m pytest tests/ -q -> 100 passed, 10 skipped
make test-geo        # python -m pytest tests/ --geo -q -> 109 passed, 1 skipped
make test-ui         # python -m pytest ui_tests/ -q -> 13 Playwright + axe-core checks
make lint            # ruff check ragevda sovra tests ui_tests
make typecheck       # mypy ragevda sovra (not fully clean; not part of make verify)
make version-check   # README == version.py == pyproject == 3.0.0
make audit           # pip-audit
```

`make verify` runs **test-geo -> lint -> version-check**. `mypy` is provided but not gated. `ruff` is configured `[tool.ruff.lint] ignore=["F821","F841","E741","E402","E702"]`; `pdf_report.py` `F821` are runtime-safe PEP-562 `__getattr__` lazy imports, not real errors.

## Installation

Requirements: Python 3.10+, ~1.8 GB free for FULL models (~450 MB for LITE), and the spaCy English model.

```bash
# 1. clone, then create a venv
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # Linux / macOS

# 2. install (uv preferred; pip shim also works)
uv sync
# ...or: pip install -r requirements.txt

# 3. NER model
python -m spacy download en_core_web_sm

# 4. (recommended) pre-cache embedding + sentiment models so audits run offline
python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('nomic-ai/nomic-embed-text-v1.5')"

# 5. verify
sovra --version                       # -> sovra 3.0.0
python -m pytest tests/ --geo -q      # -> 109 tests with GEO gates
```

Resilience guarantee: if a requested model isn't cached, SOVRA falls back to the best real locally-available model instead of crashing  -  and with `require_real_models: true` (default) it aborts loudly rather than emitting degraded numbers. The TF-IDF fallback is explicit opt-in only (`RAGEVDA_ALLOW_FALLBACK=1`).

## Quick start (CLI)

```bash
# offline demo in ~30s, no network: 10 sample docs -> dashboard.html
sovra run -c examples/offline_demo/config.yaml

# generate a starter config (interactive prompts for real inputs)
sovra init -o config.yaml

# full audit from a config file
sovra run -c config.yaml

# quick run without a config file (use your own real brand details)
sovra quick \
    --brand "Northwind Analytics" \
    --topics "semantic relevance" "AI search visibility" \
    --competitors "Acme Insights" "Vertex Metrics" \
    --depth 30

# five-input interactive wizard
sovra interactive

# run-history / drift trends for a brand
sovra history --brand "Northwind Analytics" --jobs-dir web_output/jobs
```

Every run is time-boxed and observable: named phase markers move progress 6->98%, a 45s heartbeat proves liveness on slow networks, and harvest/UGC honor `RAGEVDA_HARVEST_TIMEOUT` (480s) / `RAGEVDA_UGC_TIMEOUT` (90s) instead of stalling.

## Web UI

```bash
sovra web --port 9000
# -> http://127.0.0.1:9000 (local operator UI; dark + light + compact density)
```

Three steps  -  **Inputs -> Deep Analysis -> Outputs**  -  with the form above the fold and every state reflected in the URL:

1. **Inputs.** Paste a brand or URL and hit Auto-Detect: live reconnaissance (homepage, robots/sitemap, JSON-LD, topic/competitor searches, Wikipedia check) pre-fills all 11 fields in visual order  -  brand, topics, competitors, crawl depth, locality, intent + query templates, entity weighting/ontology, ground-truth files, embedding model, SERP footprints, content feeds. Each filled field gets its own provenance chip (source + timestamp), not just an aggregate count. A FULL/LITE switch sets embedding model and harvester coherently; defaults mirror `RunConfig` (`nomic-ai/nomic-embed-text-v1.5`, `multi`, 2026 engine list). Missing fields show inline errors with focus moved to the first invalid field  -  no browser dialogs.
2. **Deep Analysis.** Run Full Audit executes every engine with **real** phase-driven progress and incrementally appended SSE logs (1s poll fallback, 45s heartbeat). The 10 engine sections lazy-load as you scroll; the global CRITICAL / HIGH RISK / WATCH / STRENGTH summary appears first, with text labels as well as colour.
3. **Outputs.** Show Outputs compiles the 12-section verified report with the TL;DR verdict card, inline verification score, glossary tooltips (hover/focus), a topic x engine SoV heatmap, citation funnel, and per-source hash + latency  -  plus ZIP / share-link / email / schedule actions.

Jobs queue persistently (SQLite, `RAGEVDA_WORKERS` pool). `/jobs` is a real board (queued / running / done / failed / cancelled, progress, duration, retry, cancel, log tail); `/jobs/<id>` is a pasteable deep link that reopens a finished job on its verdict card. `CmdK`/`Ctrl+K` opens a command palette for pages, jobs and actions. Deleting a schedule asks for confirmation and offers a 10-second undo. With an API key set (env **or** Settings UI), `/run` requires X-API-Key + CSRF token with per-IP rate limiting; every fetch passes an SSRF guard and robots.txt is enforced.

## Operator console (2026 UI)

The web UI is designed as an operator-grade, evidence-first command center: calm density, clear hierarchy, and every claim traceable to source.

| Surface | What it gives an operator |
|---|---|
| Decision-first audit flow | 3-step workflow (Configure -> Analyze -> Decide) with a 5-field guided path, optional advanced controls, and one primary CTA |
| Trust-first metrics | Proximity / invisibility / SoV / verification definitions on hover + focus, generated-at stamps, URL + hash + latency on every source row |
| Enterprise shell | Consistent nav across Audit, Jobs, History/Trends, Schedules, Settings; active `aria-current`; sticky context; theme + density controls |
| Evidence & reporting | Job deep links, shareable report routes, ZIP/export outputs, per-table CSV/copy, source-level provenance |
| Real-time execution | Real SSE progress, stage labels, heartbeat/liveness, cancellable jobs, persistent jobs board |
| Calm, readable design | Tokenized light/dark themes, tabular numerals, restrained color semantics, responsive layout, reduced-motion support |
| Keyboard-first | `Cmd`/`Ctrl+K` palette, keyboard-operable tabs/controls, skip link, visible focus, assertive live status region |
| Recovery & empty states | Actionable empty states, one-click offline demo (`/demo-run`), sample report (`/demo`), retry/correlation-friendly failure handling |
| Accessibility | WCAG 2.2 AA-oriented UI patterns, semantic tables (`scope`/`aria-sort`), non-color status cues, Playwright + axe-core checks in CI |

Secondary routes: `/jobs`, `/jobs/<id>`, `/api/jobs`, `/stream/<job>` (SSE), `/settings`, `/demo`, `/page/section/<job>/<engine>` (lazy engine HTML), `/files/<job>/bundle.zip`.

## Enterprise API

FastAPI is the enterprise path (Flask `webapp.py` is the local operator UI only  -  never serve production API traffic from it, and never run both on the same port).

```bash
uvicorn ragevda.api:app --host 127.0.0.1 --port 9000
# GET  /health               -> {"ok": true, "version": "3.0.0"} (model-free)
# POST /jobs                 -> {"job_id": ...}  (X-API-Key header)
# GET  /jobs/{id}            -> status / progress / logs
# GET  /jobs/{id}/report     -> full report.json
# OpenAPI at /docs; OTEL tracing when OTEL_EXPORTER_OTLP_ENDPOINT is set
```

## Python API

The stable import path remains `ragevda`; the `sovra` package re-exports the same public objects.

```python
from ragevda.config import RunConfig
from ragevda.orchestrator import run

cfg = RunConfig(
    target_brand="Northwind Analytics",
    industry_topics=["semantic relevance", "AI search visibility"],
    competitor_entities=["Acme Insights", "Vertex Metrics"],
    crawl_depth=50,
    harvester="multi",            # multi | searxng | duckduckgo (fallback) | file | answers
    answer_harvester="multi",     # off | brave | tavily | exa | multi (keys via env)
    answer_repeats=5,             # 5-10 for real volatility stats
    visibility_weights={"proximity": 0.7, "mention_share": 0.3},
    require_real_models=True,     # never emit fake/degraded numbers
    output_dir="./ragevda_output",
)
report = run(cfg)
# report["proximity"], report["invisibility"], report["advanced"]["visibility"],
# report["advanced"]["volatility"], report["advanced"]["drift"], ...
```

Presets: `RunConfig.full_profile(...)` (paid/local workstation) and `RunConfig.lite_profile(...)` (free-tier/phone), plus `apply_env_overrides()` for `RAGEVDA_LITE` / `RAGEVDA_ALLOW_FALLBACK` / fetch tuning.

## Inputs

Core inputs:

| Field | Type | Notes |
|---|---|---|
| `target_brand` | str | Your exact brand / site name (placeholders blocked) |
| `industry_topics` | List[str] | 1-20 real topics; each embedded as a concept |
| `competitor_entities` | List[str] | 1-15 real competitors |
| `crawl_depth` | int 1-200 | Pages scraped per query |
| `locality` | str \| None | e.g. `US`, `UK`; null = global |
| `harvester` | str | `multi` (SearXNG + paid APIs + UGC, recommended) | `duckduckgo` fallback-only | `searxng` | `answers` | `file` |
| `answer_harvester` | str | `multi` (Brave/Tavily/Exa via env keys)  -  without this, no tool is a GEO tool |
| `embedding_model` | str | `nomic-ai/nomic-embed-text-v1.5` FULL default; MiniLM LITE-only |
| `spacy_model` | str | spaCy NER checkpoint, auto-falls-back to an installed real model |

The web form mirrors these defaults (FULL = nomic + multi, LITE = MiniLM + DuckDuckGo; 2026 engine matrix). Enterprise inputs (all optional, validated by Pydantic v2 with junior-readable errors): `search_intent` (informational / transactional / comparison / research / local / qa), `query_templates`, `prompt_frames` x `personas` x `prompt_volume`, `content_feeds` (RSS/sitemaps), `serp_footprints` (`engine|label|url`), `entity_aliases` / `entity_domains` / `entity_weighting` / `ontology_aliases`, `chunk_tokens` / `chunk_overlap_tokens` / `target_entity_density` / `top_k_retrieval`, 10-engine `engine_matrix`, `gsc_credentials` / `ga4_property` / `drift_webhook_url`, `api_key` / `fetch_allowlist`, Ollama `ollama_base_url` / `ollama_model`, eval thresholds. The new opt-in surface  -  `auth`, `tenancy`, `rate_limit`, `observed_answers`, `crawler_logs`, `entity_kg`, `mmm`, `share_of_source`  -  is documented in `config.example.yaml`. Template with every field explained: `config.example.yaml`.

## Features

| # | Engine | Output |
|---|---|---|
| 1 | Zero-cost multi-source harvester (SearXNG + paid APIs -> DDG fallback, Reddit + YouTube UGC core, live LLM answer harvester) | Documents with real URLs, hashes, latency, HTTP status |
| 2 | Local embeddings (nomic default, BGE-M3/Qwen3 ready) + SQLite cache + FAISS index | Semantic vector proximity 0-1 |
| 3 | Local spaCy NER + mention detection + co-occurrence graph | Entity counts, citation gaps |
| 4 | Hybrid retrieval (BM25 + dense RRF + bge-reranker-v2-m3 cross-encoder, fail-open) | Retrieval that mirrors production RAG |
| 5 | Proximity / citation-gap / invisibility / share-of-source core | Leaderboard, pitch list, recommendations |
| 6 | Verification + freshness (headers, schema dates, liveness) | Honest 0-100 score; never fakes data |
| 7 | Transformer sentiment + persona x platform matrix + risk windows | Net sentiment −1...+1, verbatim danger quotes |
| 8 | Token density (real BPE) + displacement plan | Exact tokens-to-displace per window |
| 9 | Drift time-series + ETS-lite forecast + Slack alerts | Trend slopes, z-scores, anomalies |
| 10 | Poisoning / negative-SEO, E-E-A-T gate, entity-gain, citation-stealer, fan-out coverage | CRITICAL flags with fixes |
| 11 | Visibility score, citation funnel, prompt volumes, daily snapshots | C-suite + agency reporting |
| 12 | RAG brief + JSON-LD patch + action plan + `wp_drafts/` + Looker bundle | Closed-loop execution. llms.txt/MCP files are P2 hygiene only and **off by default** (`generate_llms_txt: false`) |
| 13 | RAGAS-style eval gates + FactCheck fixes + EVAL v2 harness | Build fails on hallucinated math |
| 14 | GSC Gen-AI impressions + GA4 LLM-referral split (wired, `configured: false` without creds) | Real attribution, never synthesised |
| 15 | Signal ROI ledger + channel caveats + Reddit API/UI bias warnings | Evidence-graded levers, honest scope |
| 16 | Per-engine source-overlap Jaccard + category-ownership probability | `advanced.overlap`, `advanced.ownership` |
| 17 | Three SoV ledgers + freshness `<30d` scored gate + economic-outcome verdict | `advanced.visibility`, `freshness.summary.freshness_gate` |
| 18 | Format + video briefs, peer-page outreach order, conditional GET cache, LSH dedupe, PWA | Closed-loop execution at lower cost |

## Key metrics

* **Semantic Vector Proximity (0-1)**  -  entity↔topic binding strength.
* **RAG Invisibility Index (%)**  -  high-relevance articles missing your brand while citing competitors.
* **Vector Share of Voice (%)**  -  your footprint in the retrieval corpus, overall + per AI engine.
* **Share of Source (%)**  -  how much of each topic's cited source set you own (opt-in).
* **Citation gap (linked / unlinked / omitted)**  -  how each entity is cited.
* **Visibility 0-100 + Position + Δ vs median**  -  configurable `visibility_weights`, with three separate SoV ledgers (mention / citation / linked) and an `economic_outcome` line.
* **Category-ownership probability + per-engine Jaccard overlap + freshness gate**  -  the 2026 durability and source-shape checks.
* **Volatility (mean ± stdev) + citation decay**  -  answer stability week-over-week.
* **Net Sentiment (−1...+1)**, **token density + tokens-to-displace**, **freshness** (live %, median age), **poisoning risk + status**, **drift trend + anomaly flag**, **verification score / verified**.
* **High-Density Off-Page Targets**  -  URLs to pitch. **Prioritized Recommendations**  -  what to do Monday morning.

## Outputs

Every audit writes a self-contained folder (`ragevda_output/` or `web_output/jobs/<timestamp>-<hash>/`) under the 5-output contract  -  `report.json` (machine) | `dashboard.html` (human) | `corpus.duckdb` + `drift_timeseries.duckdb` (analyst) | `rag_content_brief.md` + `action_plan` + `wp_drafts/` (action) | Looker bundles. The CSVs (`proximity_scores`, `entity_citation_summary`, `off_page_targets`, `recommendations`, `sources`, `verification`, `sentiment_audit`, `share_of_voice_heatmap`, `token_density_adjuster`, `poisoning_*`, `semantic_drift`, ...) are written directly into that same output folder, alongside `report.json` and `dashboard.html`  -  not into a separate archive.

In the web UI you can also download the entire job folder as `bundle.zip`, copy a read-only `/jobs/<id>` link, email the report, or schedule a recurring delivery. The Outputs page renders the SoV heatmap and citation funnel in HTML with text equivalents, and the dashboard shows each source's content hash and fetch latency inline.

Query DuckDB directly: `SELECT url, title, http_status, age_days FROM sources ORDER BY age_days;`

## Deploy (LITE vs FULL)

| | LITE (free 512 MB / any gadget) | FULL (paid 2GB+ / local) |
|---|---|---|
| Image | `Dockerfile.render` | `Dockerfile` |
| Deps | `requirements.render.txt` (CPU torch, no reranker/pandas/reportlab/faiss) | `requirements.txt` / `pyproject.toml` |
| Embeddings | MiniLM-90MB | nomic -> BGE-M3 / Qwen3 |
| Boot / audit RSS | ~180-250 MB / ~380-450 MB | ~400 MB+ / ~1.8 GB |
| Serving | gunicorn 1 worker x 2 threads, model-free `/health` | gunicorn 1 worker x 8 threads |

The web **Settings** page manages SearXNG/Ollama endpoints, Slack completion webhook, API key, tenant label and per-IP rate limit in `web_output/ui_settings.json` (no YAML editing on the server); secrets are encrypted at rest (`SOVRA_SETTINGS_KEY` or a local `0600` key file). The operator UI ships as an installable PWA (`/manifest.webmanifest`, `/sw.js`) with a cached app shell. Both images run as a non-root user with `HF_HUB_OFFLINE=1`; the FULL image pre-caches models at build time. `docker-compose.yml` binds the web UI to `127.0.0.1:9000`, pins SearXNG/Ollama images, keeps Ollama off the host network, and sets resource limits. Required env on Render: `RAGEVDA_LITE=1`, `RAGEVDA_ALLOW_FALLBACK=1`, `RAGEVDA_DISABLE_RERANKER=1`, `RAGEVDA_WORKERS=1` (all in `render.yaml`). Optional: `RAGEVDA_API_KEY`, `BRAVE_API_KEY` / `TAVILY_API_KEY` / `EXA_API_KEY`, `AI_CRAWLER_LOG`, `GSC_CREDENTIALS` / `GA4_PROPERTY`. Free services sleep  -  `/health` must return `{"ok": true}` once awake. If the deploy URL 404s, the service was likely created manually: either create it as a Blueprint from `render.yaml` or set Dockerfile Path to `./Dockerfile.render` and redeploy.

## Docs

Deep dives live in `docs/`  -  start with the map, not the walls of text:

* `docs/SAMPLE_DASHBOARD.md` | `docs/TOUR.md` (60-sec GIF storyboard) | `docs/VOLATILITY.md` | `docs/EXEC_VERDICT.md`
* `docs/FEEDS_IMPORTER.md` | `docs/CRAWLER.md` | `docs/ATTRIBUTION_GUIDE.md` | `docs/PRIVACY.md` (our SOC 2 answer)
* `docs/EVAL_V2.md` | `EVAL.md` | `docs/PUBLISHING.md` (PyPI + GHCR) | `docs/EMBEDDINGS.md` | `docs/SERVING.md` (FastAPI-first) | `docs/SCOPE_2026.md` (what was demoted and why + US/EU/IN-BR nuance)
* `docs/GUIDE_FULL.md`  -  the complete historical technical reference.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| SearXNG UNREACHABLE, fell back to DuckDuckGo | URL not listening / unresolvable | Point `searxng_base_url` at a live instance or accept the fallback (working as designed) |
| 401 / missing spaCy / embedding model | Not installed / cached | Tool auto-falls-back to a real local model; or `python -m spacy download ...` / pre-cache the checkpoint |
| HTTP 403/401/402 fetch warnings | Paywalled / bot-blocked sites | Expected  -  skipped, only fetchable pages kept |
| `verified: false` / low score | Thin corpus, partial provenance | Honest low confidence, not a crash  -  widen topics/feeds |
| Old UI after updating | Server doesn't hot-reload | Restart `sovra web`, hard-refresh (Ctrl+Shift+R) |
| "Waking the service..." / fetch failure on a sleeping host | Free-tier cold start (~60s) | UI retries automatically and shows a correlation ID  -  retry from the error card or reopen the job link |
| Analysis table looks empty | Engine section lazy-loads on scroll | Scroll to the section or use the jump nav; each fetches its own `/page/section/<job>/<engine>` fragment |
| Audit feels "stuck" | Slow hosts / big embedding batches | Watch the real phase label and 45s heartbeat; narrow scope (`max_pages` 40-80, `crawl_depth` 10-20) or set `RAGEVDA_LITE=1` |
| Audit too slow overall | 200 pages x retries + CPU transformers | Triage config (~3-5 min) or add Brave/Tavily/Exa keys to skip dead-end fetches |

## Responsible use

Scores are model-derived estimates  -  decision support, then verify outreach manually. Keep concurrency small (default 8), honor robots.txt and each site's Terms, throttle when asked. Zero-cost search can rate-limit: for production volume run your own SearXNG or use file mode. Nothing leaves your machine; `require_real_models: true` guarantees no silent synthetic numbers.

## Roadmap / Contributing / Author / License

* Near-term and shipped items: `ROADMAP.md`.
* Contributions welcome per `CONTRIBUTING.md`; security policy in `SECURITY.md` (supported: 3.0.x).
* Author: Dipak Jadhav ([@dipakjad1993](https://github.com/dipakjad1993))  -  applied AI engineer building cost-aware, fully-local LLM systems. Star the repo if auditable share-of-voice intelligence matters to you.
* License: MIT  -  use it, improve it, and stop buying low-tier links in a 2016 bubble.
