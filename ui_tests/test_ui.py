"""WCAG 2.2 AA gate + keyboard-first walkthrough + visual snapshots per surface."""
from __future__ import annotations

from pathlib import Path

import pytest

AXE_URL = "https://cdnjs.cloudflare.com/ajax/libs/axe-core/4.10.2/axe.min.js"
SURFACES = ["/", "/jobs", "/history", "/schedules", "/settings"]
BASELINES = Path(__file__).parent / "baselines"


def test_keyboard_walkthrough_and_palette(page, server):
    page.goto(server + "/")
    assert page.locator(".skip-link").count() == 1
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.className").find("skip-link") >= 0
    page.keyboard.press("Control+k")
    assert page.locator("#palette").is_visible()
    page.keyboard.type("jobs board")
    page.keyboard.press("Enter")
    page.wait_for_url("**/jobs")
    assert page.locator("h2", has_text="Jobs board").count() == 1


def test_stepper_keyboard_and_aria(page, server):
    page.goto(server + "/")
    page.locator("#step1").focus()
    page.keyboard.press("Enter")
    assert page.locator("#step1").get_attribute("aria-selected") == "true"
    page.keyboard.press("Control+k")
    assert page.locator("#palette").is_visible()
    page.keyboard.press("Escape")
    assert not page.locator("#palette").is_visible()


def test_theme_and_density_persist_across_pages(page, server):
    page.goto(server + "/")
    page.locator("#themeBtn").click()
    page.locator("#densityBtn").click()
    expected = page.locator("body").get_attribute("data-theme")
    assert expected in ("light", "dark")
    assert "dense" in (page.locator("body").get_attribute("class") or "")
    for path in ("/history", "/schedules", "/settings", "/jobs"):
        page.goto(server + path)
        assert page.locator("body").get_attribute("data-theme") == expected, path
        assert "dense" in (page.locator("body").get_attribute("class") or ""), path


@pytest.mark.parametrize("surface", SURFACES)
def test_axe_wcag_aa(page, server, surface):
    page.goto(server + surface)
    page.add_script_tag(url=AXE_URL)
    results = page.evaluate("""async () => {
      return await axe.run(document, { runOnly: { type: 'tag', values: ['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa'] } });
    }""")
    bad = [v for v in results["violations"] if v.get("impact") in ("serious", "critical")]
    assert not bad, [(v["id"], v.get("impact"), [n["html"][:120] for n in v["nodes"][:3]]) for v in bad]


@pytest.mark.parametrize("surface", SURFACES)
def test_visual_snapshot_per_surface(page, server, surface):
    """Layout snapshot: main surface visible, no overflow, screenshot persisted."""
    page.goto(server + surface)
    page.wait_for_load_state("networkidle")
    png = page.screenshot(full_page=False)
    assert len(png) > 10_000
    box = page.locator("#main").bounding_box()
    assert box and box["width"] >= 900 and box["height"] >= 300
    overflow = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
    assert overflow <= 2, f"horizontal overflow on {surface}: {overflow}px"
    BASELINES.mkdir(exist_ok=True)
    name = surface.strip("/").replace("/", "_") or "index"
    (BASELINES / f"{name}.png").write_bytes(png)
