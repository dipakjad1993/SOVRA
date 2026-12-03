# SOVRA — enterprise AI-search (GEO) share-of-voice intelligence.
# Build:  docker build -t sovra .
# Run:    docker compose up web   (or: docker run --rm -p 127.0.0.1:9000:9000 sovra)
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HUB_OFFLINE=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
        libxml2 libxslt1.1 \
    && rm -rf /var/lib/apt/lists/*

# The project itself is installed by `-e .` via hatchling, so build metadata
# (pyproject.toml + README.md) and both packages must exist before pip runs.
COPY requirements.txt pyproject.toml README.md ./
COPY ragevda/ ./ragevda/
COPY sovra/ ./sovra/
RUN pip install --upgrade pip && pip install -r requirements.txt \
    && pip install gunicorn \
    && python -m spacy download en_core_web_sm

# Pre-cache the default embedding + sentiment models at build time so every
# audit-time run stays offline (HF_HUB_OFFLINE=1 in the running container).
RUN HF_HUB_OFFLINE=0 python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('nomic-ai/nomic-embed-text-v1.5')" \
  && HF_HUB_OFFLINE=0 python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')" \
  && HF_HUB_OFFLINE=0 python -c "from transformers import AutoTokenizer, AutoModelForSequenceClassification as M; AutoTokenizer.from_pretrained('tabularisai/multilingual-sentiment-analysis'); M.from_pretrained('tabularisai/multilingual-sentiment-analysis')"

COPY config.example.yaml ./

RUN useradd -m -u 10001 sovra && mkdir -p /app/web_output && chown -R sovra:sovra /app
USER sovra

EXPOSE 9000
VOLUME ["/app/web_output"]
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 CMD python -c "import os,urllib.request;urllib.request.urlopen('http://127.0.0.1:'+os.environ.get('PORT','9000')+'/health',timeout=3)"
# Render/Heroku-style platforms inject $PORT and require 0.0.0.0; local docker
# stays loopback-only unless RAGEVDA_BIND is set explicitly.
# Production serving: gunicorn workers MUST stay 1 — audits, the scheduler and
# the in-memory job cache live in-process; threads (8) handle polling.
CMD ["sh", "-c", "if [ -n \"$PORT\" ]; then HOST=0.0.0.0; else HOST=${RAGEVDA_BIND:-127.0.0.1}; fi; P=${PORT:-9000}; if python -c \"import gunicorn\" 2>/dev/null; then exec gunicorn 'ragevda.webapp:create_app()' --bind \"$HOST:$P\" --workers 1 --threads 8 --timeout 600 --access-logfile -; else exec python -m ragevda.cli web --host \"$HOST\" --port \"$P\"; fi"]
