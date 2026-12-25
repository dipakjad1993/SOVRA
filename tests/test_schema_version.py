"""CI guard: report shape must be versioned and pins must match."""
from __future__ import annotations

import json
import pathlib

from ragevda.orchestrator import REPORT_SCHEMA_VERSION


def test_schema_version_is_semver():
    parts = REPORT_SCHEMA_VERSION.split(".")
    assert len(parts) == 3
    assert all(p.isdigit() for p in parts)


def test_schema_version_in_report_builder():
    src = pathlib.Path("ragevda/orchestrator.py").read_text(encoding="utf-8")
    key = '"schema_version": REPORT_SCHEMA_VERSION'
    assert src.count(key) >= 2


def test_looker_manifest_declares_schema_version():
    for p in pathlib.Path("docs").rglob("*.json"):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            continue
        if isinstance(data, dict) and "schema_version" in data:
            assert data["schema_version"] == REPORT_SCHEMA_VERSION, p
