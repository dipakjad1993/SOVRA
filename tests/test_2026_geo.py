"""Regression tests for the 2026 GEO review implementation."""
from __future__ import annotations

import json
import types

import pytest

from ragevda.config import RunConfig
from ragevda.config_schema import validate_dict
from ragevda.analysis import visibility as vis_mod
from ragevda.analysis.overlap import overlap_matrix
from ragevda.analysis.channel_caveats import channel_caveats
from ragevda.analysis.ownership import ownership_report
from ragevda.analysis.signal_roi import signal_roi_report, top_levers
from ragevda.reporting.verdict import compute_exec_verdict
from ragevda.orchestrator import _dedupe, _conditional_get, REPORT_SCHEMA_VERSION


def _cfg(**kw):
    base = dict(target_brand="Northwind Analytics",
                competitor_entities=["Acme Cloud", "Globex"],
                industry_topics=["analytics"])
    base.update(kw)
    return RunConfig(**base)


def test_visibility_weights_renormalise():
    w = vis_mod._resolve_weights({"proximity": 1.4, "mention_share": 0.6})
    assert w["proximity"] == pytest.approx(0.7)
    assert w["mention_share"] == pytest.approx(0.3)
    assert vis_mod._resolve_weights(None)["proximity"] == pytest.approx(0.7)


def test_config_schema_accepts_visibility_weights():
    d = json.loads(json.dumps({
        "target_brand": "Northwind Analytics",
        "competitor_entities": ["Acme Cloud"],
        "industry_topics": ["analytics"],
        "visibility_weights": {"proximity": 0.8, "mention_share": 0.2},
    }))
    validate_dict(d)
    assert d["visibility_weights"] is not None


def test_overlap_matrix_real_metadata():
    docs = [
        types.SimpleNamespace(source_type="web", url="https://a.com/1", title="A"),
        types.SimpleNamespace(source_type="web", url="https://b.com/2", title="B"),
        types.SimpleNamespace(source_type="answer", url="https://chatgpt.com/a",
                              title="ans", metadata={"engine": "ChatGPT",
                                                     "cited_urls": ["https://a.com/1",
                                                                    "https://c.com/3"]}),
    ]
    out = overlap_matrix(docs, ["ChatGPT"])
    assert out["configured"] is True
    row = out["organic_x_engine"][0]
    assert row["engine"] == "ChatGPT"
    assert row["jaccard_vs_organic"] == pytest.approx(1 / 3, abs=1e-3)
    assert row["outside_harvested_corpus_pct"] == pytest.approx(50.0)


def test_overlap_fail_open():
    out = overlap_matrix([types.SimpleNamespace(source_type="web", url="https://a.com")])
    assert out["configured"] is False and "answer_harvester" in out["reason"]


def test_channel_caveats_api_vs_ui():
    api = channel_caveats(_cfg(answer_harvester="multi", ugc_reddit=True))
    assert any(c["id"] == "reddit_api_channel" and c["severity"] == "high"
               for c in api["caveats"])
    assert "0%" in api["caveats"][0]["detail"] and "44%" in api["caveats"][0]["detail"]
    off = channel_caveats(_cfg(answer_harvester="off"))
    assert off["caveats"][0]["severity"] == "info"


def test_ownership_laplace_probability():
    drift = {"per_topic": [{
        "topic": "analytics", "sov_pct": 40.0, "competitor_max_sov": 30.0,
        "sov_history": [40, 38, 41, 39],
        "competitor_sov_history": [30, 40, 35, 42],
    }]}
    out = ownership_report(drift, "Northwind Analytics")
    row = out["rows"][0]
    assert row["runs_paired"] == 4 and row["runs_won"] == 2
    assert row["ownership_probability"] == pytest.approx(0.5)
    assert row["status"] == "CONTESTED"
    assert out["evidence"]["owner_month_over_month_retention_pct"] == 90.4


def test_ownership_single_run_never_certain():
    drift = {"per_topic": [{"topic": "t", "sov_pct": 50.0,
                            "competitor_max_sov": 20.0}]}
    assert ownership_report(drift)["rows"][0]["ownership_probability"] == 0.75


def test_signal_roi_and_verdict_ledgers():
    cfg = _cfg()
    roi = signal_roi_report({"citation_gap": {}}, cfg, docs=[])
    assert roi["evidence_base"]["brands"] == 75000
    rep = {
        "meta": {"config": {"target_brand": "Northwind Analytics"}},
        "advanced": {
            "visibility": {"table": [{
                "entity": "Northwind Analytics", "visibility": 55.0, "position": 1,
                "mentions": 100, "citations_linked": 25,
                "sov_ledgers": {"mention_sov_pct": 50.0, "citation_sov_pct": 30.0,
                                "linked_sov_pct": 20.0},
            }], "delta_vs_median": 2.0},
            "ownership": {"mean_ownership_probability": 0.8},
            "signal_roi": roi,
        },
        "invisibility": {"composite_invisibility_index_pct": 30.0},
    }
    v = compute_exec_verdict(rep, "Northwind Analytics")
    assert v["sov_ledgers"]["linked_sov_pct"] == 20.0
    assert "Three ledgers" in v["economic_outcome"]
    assert "Category-ownership probability 80%" in v["economic_outcome"]
    assert isinstance(top_levers(roi, 3), list)


def test_settings_seal_roundtrip(tmp_path, monkeypatch):
    from ragevda import webapp
    monkeypatch.setattr(webapp, "_SETTINGS_FILE", str(tmp_path / "ui_settings.json"))
    monkeypatch.delenv("SOVRA_SETTINGS_KEY", raising=False)
    webapp.save_settings({"slack_webhook": "https://hooks.slack.com/secret",
                          "api_key": "sk-123456"})
    raw = (tmp_path / "ui_settings.json").read_text(encoding="utf-8")
    assert "hooks.slack.com/secret" not in raw and "sk-123456" not in raw
    assert "enc:v1:" in raw
    loaded = webapp.load_settings()
    assert loaded["slack_webhook"] == "https://hooks.slack.com/secret"
    assert loaded["api_key"] == "sk-123456"


class _Resp:
    def __init__(self, code, text="", headers=None, url="https://a.com/1"):
        self.status_code = code
        self.text = text
        self.headers = headers or {}
        self.url = url


class _Client:
    def __init__(self, responses):
        self.responses = responses
        self.calls = []

    def get(self, url, **kw):
        self.calls.append((url, kw.get("headers", {})))
        return self.responses.pop(0)


def test_conditional_get_304_reuses_cached_body(tmp_path, monkeypatch):
    from ragevda import orchestrator
    monkeypatch.setattr(orchestrator, "_http_cache_dir", lambda: str(tmp_path))
    c = _Client([_Resp(200, "hello body", {"etag": '"abc"'}),
                 _Resp(304, "", {"etag": '"abc"'})])
    first = _conditional_get(c, "https://a.com/1")
    second = _conditional_get(c, "https://a.com/1")
    assert first == (200, "hello body", "https://a.com/1", False)
    assert second == (200, "hello body", "https://a.com/1", True)
    assert second[3] is True
    assert c.calls[1][1].get("If-None-Match") == '"abc"'


def test_dedupe_lsh_removes_near_duplicate():
    cfg = _cfg(dedupe_near=True, near_dup_threshold=0.95)
    text = " ".join(f"token{i}" for i in range(60))
    near = " ".join(["token0"] + [f"token{i}" for i in range(1, 59)] + ["extra"])
    a = types.SimpleNamespace(url="https://a.com/1", domain="a.com", title="A",
                              text=text)
    b = types.SimpleNamespace(url="https://b.com/1", domain="b.com", title="B",
                              text=" ".join(f"other{i}" for i in range(60)))
    c = types.SimpleNamespace(url="https://c.com/1", domain="c.com", title="C",
                              text=near)
    uniq, removed = _dedupe([a, b, c], cfg)
    assert len(uniq) == 2 and removed == 1
    assert uniq[0] is a and uniq[1] is b


def test_schema_version_semver():
    assert len(REPORT_SCHEMA_VERSION.split(".")) == 3
