# Roadmap

## Shipped

- [x] SOVRA 3.0.0 rebrand, `sovra` + legacy `ragevda` CLI entry points, and the `sovra` alias package.
- [x] Single source of truth for version 3.0.0 (`pyproject.toml`, `ragevda/version.py`, README, docs).
- [x] `examples/offline_demo` 10-doc file-mode corpus runs offline in <30 s.
- [x] CI matrix Python 3.10/3.11/3.12/3.13 + `ruff` + `pytest --geo` badge.
- [x] `gh-pages` branch serving a redacted sample `dashboard.html`; sample publish tool redacts dashboard URLs too.
- [x] Release artifacts: sample `report.json` + `dashboard.html` attached to GitHub releases; PyPI + GHCR publish workflows.
- [x] `analysis/auto_probe.py` and `reporting/deep_analysis.py` split into per-engine modules.
- [x] Real `robots.txt` enforcement via `urllib.robotparser` in harvest fetch paths (fail-open, cached).
- [x] Lock around web job registry + scheduler callback (no double-fire).
- [x] EVAL v2 protocol + hand-label harness with a 5-row in-repo sample.
- [x] FastAPI-first serving with API-key auth, per-IP rate limiting, CSRF, SSRF guard, persistent SQLite queue.
- [x] LITE profile (`Dockerfile.render`, `requirements.render.txt`, `render.yaml`), model-free `/health`.
- [x] SearXNG + Ollama one-command stack behind the `full` compose profile (Ollama not published to the host).
- [x] Container hardening: non-root, loopback binding, `/health` healthcheck, pinned images, resource limits.
- [x] Opt-in config surface: `auth`, `tenancy`, `rate_limit`, `observed_answers`, `crawler_logs`, `entity_kg`, `mmm`, `share_of_source`.

## Next (3.1 — wiring the new surface)

- [ ] Wire `auth` / `tenancy` / `rate_limit` into the FastAPI job layer with per-tenant quotas.
- [ ] Ingest `observed_answers` samples into the citation ledger and SoV math.
- [ ] Consume `crawler_logs` directly from the config path (today: `AI_CRAWLER_LOG` env).
- [ ] Build the entity knowledge graph from `entity_kg` aliases/relations.
- [ ] Add `mmm` channel attribution and `share_of_source` to the executive verdict card.

## Later

- [ ] Hand-labeled EVAL v2 set of 50 docs published as a release artifact.
- [ ] Coverage to 60% (harvester fallback, drift math, poisoning heuristics).
- [ ] Multilingual NER (`xx_ent_wiki_sm`) with per-document language auto-detect.
- [ ] Near-duplicate cosine dedup honouring `near_dup_threshold` (currently exact-only).
- [ ] Hosted demo with a redacted corpus outside the free tier's sleep cycle.
