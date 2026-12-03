# Publishing — pip + Docker (GHCR)

`uv sync` is for devs. Adoption needs one-liners:

* **PyPI (`pip install sovra`)**: build backend is hatchling;
  `.github/workflows/publish.yml` builds + publishes on GitHub Release.
  Until first publish, install from source: `pip install -e .` then
  `python -m spacy download en_core_web_sm`. The `ragevda` import path and
  console script remain available for backward compatibility.
* **Docker (GHCR versioned images)**: `Dockerfile` = FULL
  (nomic + hybrid + reranker), `Dockerfile.render` = LITE (MiniLM-90MB,
  reranker/hybrid OFF, model-free `/health`, fits 512 MB free tier).
  `publish.yml` builds + pushes `ghcr.io/<owner>/sovra:<version>` on
  release. Until then: `docker build -f Dockerfile.render -t sovra:lite .`.
* **Versions**: single source `ragevda/version.py`; CI `version-check`
  asserts README == version.py == pyproject. Bump all three together (3.0.0).

Status: workflow files ship in this release; the next tagged release is
`v3.0.0`. No secrets needed in-repo.
