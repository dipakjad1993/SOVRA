"""Playwright + axe-core UI tests (optional; run with `make test-ui`)."""
from __future__ import annotations

import os
import subprocess
import sys
import time

import pytest

pytest.importorskip("playwright.sync_api", reason="install playwright for UI tests")

PORT = int(os.environ.get("SOVRA_UI_PORT", "8766"))
BASE = f"http://127.0.0.1:{PORT}"
AXE_URL = "https://cdnjs.cloudflare.com/ajax/libs/axe-core/4.10.2/axe.min.js"


@pytest.fixture(scope="session")
def server():
    env = dict(os.environ, RAGEVDA_WORKERS="1")
    proc = subprocess.Popen(
        [sys.executable, "-c", f"from ragevda.webapp import run_app; run_app(port={PORT})"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env)
    import urllib.request
    for _ in range(80):
        try:
            with urllib.request.urlopen(BASE + "/health", timeout=1) as r:
                if r.status == 200:
                    break
        except Exception:
            time.sleep(0.5)
    else:
        proc.terminate()
        pytest.fail("web app did not start")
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
