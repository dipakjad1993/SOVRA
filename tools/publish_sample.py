"""Copy a run's dashboard + report into docs/sample_dashboard (redacted).

Usage:
    python tools/publish_sample.py --job ragevda_output_offline_demo

Redacts URLs containing tokens from SOVRA_REDACT_SUBSTR (comma-separated,
default: token,secret,key) in both dashboard.html and report.json.
Stdlib only so CI stays green.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from typing import Any

_URL_RE = re.compile(r"https?://[^\s\"'<>]+")


def _redact_url(url: str, needles: list[str]) -> str:
    if any(n in url.lower() for n in needles):
        return "REDACTED"
    return url


def _redact_str(value: str, needles: list[str]) -> str:
    return _URL_RE.sub(lambda m: _redact_url(m.group(0), needles), value)


def _redact_json(value: Any, needles: list[str]) -> Any:
    if isinstance(value, str):
        return _redact_str(value, needles)
    if isinstance(value, list):
        return [_redact_json(item, needles) for item in value]
    if isinstance(value, dict):
        return {key: _redact_json(item, needles) for key, item in value.items()}
    return value


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--job", default="ragevda_output_offline_demo")
    ap.add_argument("--out", default=os.path.join("docs", "sample_dashboard"))
    args = ap.parse_args()

    src_html = os.path.join(args.job, "dashboard.html")
    src_json = os.path.join(args.job, "report.json")
    if not os.path.isdir(args.job):
        print(f"sample job directory not found: {args.job}", file=sys.stderr)
        return 1
    for src in (src_html, src_json):
        if not os.path.isfile(src):
            print(f"sample file missing: {src} — run the offline demo first", file=sys.stderr)
            return 1

    raw = os.environ.get(
        "SOVRA_REDACT_SUBSTR",
        os.environ.get("RAGEVDA_REDACT_SUBSTR", "token,secret,key"),
    )
    needles = [s.strip().lower() for s in raw.split(",") if s.strip()]

    with open(src_html, encoding="utf-8") as fh:
        html = _redact_str(fh.read(), needles)
    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "dashboard.html"), "w", encoding="utf-8") as fh:
        fh.write(html)

    with open(src_json, encoding="utf-8") as fh:
        data = json.load(fh)
    prov = data.get("provenance", []) or []
    data["provenance"] = [
        p for p in prov
        if not any(r in str(p.get("url", "")).lower() for r in needles)
    ]
    data = _redact_json(data, needles)
    with open(os.path.join(args.out, "report.json"), "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)

    print(f"sample published to {args.out}/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
