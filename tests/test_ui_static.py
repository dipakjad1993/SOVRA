"""Static UI regressions: the review's launch blockers, enforced in make verify.

These run in every CI job (no browser needed) and fail if anyone re-introduces
the duplicate template, two brand names, native dialogs, emoji icons, silent
truncation, hardcoded light-mode-breaking colours, or missing a11y attributes.
"""
from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("flask", reason="Flask needed for web UI route checks")
from ragevda import webapp  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
INDEX = (ROOT / "ragevda" / "web_templates" / "index.html").read_text(encoding="utf-8")
APP_JS = (ROOT / "ragevda" / "static" / "app.js").read_text(encoding="utf-8")
APP_CSS = (ROOT / "ragevda" / "static" / "app.css").read_text(encoding="utf-8")
WEBAPP = (ROOT / "ragevda" / "webapp.py").read_text(encoding="utf-8")
NARRATIVE = (ROOT / "ragevda" / "reporting" / "narrative.py").read_text(encoding="utf-8")


def test_single_brand_name_in_ui():
    for name, text in (("index.html", INDEX), ("app.js", APP_JS), ("app.css", APP_CSS),
                       ("webapp.py", WEBAPP)):
        assert "RAG-EVDA" not in text, name
    assert "SV" in INDEX and ">SOVRA" in INDEX
    assert "SearchGPT" not in INDEX and "SearchGPT" not in WEBAPP
    assert "RAG-EVDA Report" not in (ROOT / "ragevda" / "reporting" / "dashboard.py").read_text(encoding="utf-8")


def test_no_embedded_duplicate_template():
    assert "INDEX_HTML" not in WEBAPP
    assert "__M3_STYLE__" in INDEX
    assert "window.__SOVRA_BOOT__=null;" in INDEX


def test_no_native_dialogs_and_no_emoji_icons():
    assert "alert(" not in APP_JS
    for emoji in ("📈", "⏱", "⏳", "📊"):
        assert emoji not in APP_JS and emoji not in WEBAPP and emoji not in INDEX


def test_no_hardcoded_hex_in_generated_pages():
    import re
    # Allowed: theme-color meta values + the controlled enterprise shell palette.
    allowed = {
        "#141218", "#F3EDF7", "#2563eb", "#1d4ed8", "#dbeafe", "#1e3a8a",
        "#475569", "#e2e8f0", "#0f172a", "#0f766e", "#f8fafc", "#ffffff",
        "#f1f5f9", "#e8eef5", "#dde6f0", "#94a3b8", "#d7e1ea", "#dc2626",
        "#fee2e2", "#7f1d1d", "#08306b", "#08367a", "#0b3d91", "#991b1b",
        "#bfdbfe", "#eef4ff", "#fca5a5", "#93c5fd", "#86efac", "#fcd34d", "#1e3a5f",
    }
    found = {h.lower() for h in re.findall(r"#[0-9A-Fa-f]{6}\b", WEBAPP)} - {a.lower() for a in allowed}
    assert not found, found


def test_primary_inputs_have_inline_errors_and_describedby():
    for field in ("target_brand", "industry_topics", "competitor_entities"):
        assert f'id="err-{field}"' in INDEX
        assert f'err-{field}"' in INDEX and "aria-describedby" in INDEX
    assert "novalidate" in INDEX
    assert "showFieldError" in APP_JS and "focus()" in APP_JS


def test_stepper_is_keyboard_accessible():
    assert INDEX.count('class="step"') >= 2 or INDEX.count('class="step active"') >= 1
    for step in ("step1", "step2", "step3"):
        assert f'id="{step}" role="tab"' in INDEX
        assert "aria-selected" in INDEX
        assert "<button" in INDEX
    assert "aria-controls" in INDEX


def test_skip_link_live_regions_scope_and_density():
    assert 'class="skip-link"' in INDEX
    assert 'role="alert"' in INDEX and 'aria-live="assertive"' in INDEX
    assert "data-def" in APP_JS and "tabular-nums" in APP_CSS
    assert "sovra-density" in APP_JS
    assert "scope" in APP_JS or "scope='col'" in NARRATIVE
    assert 'aria-sort' in APP_JS


def test_engine_defaults_match_readme_2026_list():
    for engine in ("ChatGPT", "Claude", "Meta AI", "DeepSeek", "Google AI Mode"):
        assert engine in INDEX and engine in WEBAPP
    assert "nomic-ai/nomic-embed-text-v1.5" in INDEX
    assert "value=\"multi\" selected" in INDEX
    assert "profileSwitch" in INDEX


def test_no_silent_truncation_caps():
    assert "[:60]" not in NARRATIVE and "[:25]" not in NARRATIVE
    assert "top 60" not in NARRATIVE and "top 25" not in NARRATIVE


def test_real_progress_and_streaming():
    assert "4%" not in APP_JS and "Math.max(4" not in APP_JS
    assert "EventSource" in APP_JS and "log_count" in APP_JS
    assert "/stream/" in WEBAPP and "text/event-stream" in WEBAPP
    assert "pushState" in APP_JS and "popstate" in APP_JS
    assert "confirmDialog" in APP_JS and "Undo" in APP_JS


def test_single_shell_across_secondary_pages():
    assert "def _page(title: str, body: str, active: str" in WEBAPP
    assert 'aria-current="page"' in WEBAPP
    assert "def job_deeplink" in WEBAPP
    assert "def jobs_board" in WEBAPP
    assert "def settings_page" in WEBAPP
    for emoji in ("⏱", "📈"):
        assert emoji not in WEBAPP


@pytest.fixture()
def client():
    app = webapp.create_app()
    app.config["TESTING"] = True
    return app.test_client()


def test_routes_and_deep_link(client):
    for path in ("/", "/jobs", "/api/jobs", "/history", "/schedules", "/settings",
                 "/demo", "/stream/does-not-exist"):
        r = client.get(path)
        assert r.status_code == 200, path
    r = client.get("/jobs/20260912-102825-025cb8")
    assert r.status_code == 200
    assert b"window.__SOVRA_BOOT__=\"20260912-102825-025cb8\"" in r.data
    assert b"__M3_STYLE__" not in r.data


def test_shell_a11y_on_every_page(client):
    for path in ("/jobs", "/history", "/schedules", "/settings"):
        html = client.get(path).get_data(as_text=True)
        assert 'class="skip-link"' in html, path
        assert 'aria-current="page"' in html, path
        assert 'id="shellTheme"' in html and 'id="shellDensity"' in html, path
        ths = html.count("<th ") + html.count("<th>")
        scoped = html.count('scope="col"') + html.count("scope='col'")
        assert scoped >= ths, (path, ths, scoped)


def test_incremental_status_and_sse(client):
    r = client.get("/status/does-not-exist?since=5")
    assert r.status_code == 200
    assert r.get_json()["status"] == "not_found"


def test_settings_are_manageable_from_ui(client, tmp_path, monkeypatch):
    monkeypatch.setattr(webapp, "_SETTINGS_FILE", str(tmp_path / "ui_settings.json"))
    r = client.post("/settings", data={"slack_webhook": "https://hooks.slack.com/test",
                                       "searxng_base_url": "http://localhost:8080",
                                       "api_key": ""})
    assert r.status_code == 200
    s = webapp.load_settings()
    assert s["slack_webhook"] == "https://hooks.slack.com/test"
    assert s["searxng_base_url"] == "http://localhost:8080"


def test_dashboard_and_outputs_render_with_a11y(client):
    import json
    p = ROOT / "web_output" / "jobs" / "20260912-102825-025cb8" / "report.json"
    if not p.exists():
        pytest.skip("sample job not present")
    data = json.loads(p.read_text(encoding="utf-8"))
    from ragevda.reporting.dashboard import render_dashboard
    from ragevda.reporting.narrative import outputs_html
    dash = render_dashboard(data)
    assert "<h1 class=\"m3-h1\">SOVRA Report</h1>" in dash
    assert '<th scope="col">' in dash
    assert "Content hash" in dash and "Latency" in dash
    out = outputs_html(data, "20260912-102825-025cb8")
    assert 'data-def=' in out
    assert "Download All (ZIP)" in out and "Copy shareable link" in out
    assert '<th scope="col">' in out
