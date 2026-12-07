"""Playwright + axe-core UI tests (optional; run with `make test-ui`)."""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

pytest.importorskip("playwright.sync_api", reason="install playwright for UI tests")

PORT = int(os.environ.get("SOVRA_UI_PORT", "8766"))
BASE = f"http://127.0.0.1:{PORT}"
AXE_URL = "https://cdnjs.cloudflare.com/ajax/libs/axe-core/4.10.2/axe.min.js"


@pytest.fixture(scope="session")
def server():
    env = dict(os.environ, RAGEVDA_WORKERS="1")
    log = Path(__file__).parent / "server.err"
    with log.open("wb") as err:
        proc = subprocess.Popen(
            [sys.executable, "-c", f"from ragevda.webapp import run_app; run_app(port={PORT})"],
            stdout=err, stderr=err, env=env)
        import urllib.request
        ready = False
        for _ in range(80):
            if proc.poll() is not None:
                break
            try:
                with urllib.request.urlopen(BASE + "/health", timeout=1) as r:
                    if r.status == 200:
                        ready = True
                        break
            except Exception:
                time.sleep(0.5)
        if not ready:
            tail = log.read_text(encoding="utf-8", errors="replace")[-2000:]
            proc.terminate()
            pytest.fail("web app did not start:\n" + tail)
    yield BASE
    proc.terminate()
    proc.wait(timeout=10)


@pytest.fixture()
def page(server):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(viewport={"width": 1440, "height": 900},
                                  reduced_motion="reduce")
        pg = ctx.new_page()
        yield pg
        ctx.close()
        browser.close()
