"""Automated verification for the HelixSkills showcase site bundle."""
import functools
import http.server
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[1]
SITE_DIR = REPO_ROOT / "site"
BUILD_SCRIPT = SITE_DIR / "scripts" / "build_site.py"
PLUME_SRC = REPO_ROOT / "skills" / "helix-design" / "examples" / "showcase"
INTERFERENCE_SRC = REPO_ROOT / "skills" / "helix-luma" / "examples" / "interference.html"

CANONICAL_ASSETS = (
    "plume-desktop.webp",
    "plume-phone.webp",
    "plume-detail.webp",
    "marea-source.webp",
    "marea-edited.webp",
    "marea-masks.webp",
    "marea-gain.webp",
    "marea-poster.webp",
    "interference.webp",
)

CANONICAL_RECIPES = (
    "marea-edit.json",
    "marea-gain.json",
    "marea-masks-viz.json",
    "marea-poster.json",
    "plume-detail.json",
)

SILENT_SOURCES = (
    "index.html",
    "marea/index.html",
    "app.js",
    "marea/marea.js",
)


def _srgb_channel_to_linear(value: int) -> float:
    s = value / 255.0
    return s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4


def _relative_luminance(hex_color: str) -> float:
    raw = hex_color.lstrip("#")
    r = _srgb_channel_to_linear(int(raw[0:2], 16))
    g = _srgb_channel_to_linear(int(raw[2:4], 16))
    b = _srgb_channel_to_linear(int(raw[4:6], 16))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast_ratio(fg: str, bg: str) -> float:
    l1 = _relative_luminance(fg)
    l2 = _relative_luminance(bg)
    lighter, darker = (l1, l2) if l1 >= l2 else (l2, l1)
    return (lighter + 0.05) / (darker + 0.05)


def _parse_hex_vars(block: str) -> dict[str, str]:
    found: dict[str, str] = {}
    for name, hex_val in re.findall(r"--([a-z0-9-]+):\s*(#[0-9a-fA-F]{6})\s*;", block):
        found.setdefault(name, hex_val)
    return found


def _extract_css_block(css_text: str, selector_pattern: str) -> str:
    match = re.search(selector_pattern + r"\s*\{([^}]*)\}", css_text, flags=re.DOTALL)
    if not match:
        raise AssertionError(f"Could not find CSS block matching {selector_pattern!r}")
    return match.group(1)


def _collect_tree_bytes(root: Path) -> dict[str, bytes]:
    return {
        str(p.relative_to(root)): p.read_bytes()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def _find_chromium() -> str | None:
    for name in ("chromium", "chromium-browser", "google-chrome"):
        path = shutil.which(name)
        if path:
            return path
    return None


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:  # noqa: A002
        pass


class _StaticServer:
    def __init__(self, directory: Path) -> None:
        self.directory = directory
        handler = functools.partial(_QuietHandler, directory=str(directory))
        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.port = self.httpd.server_address[1]
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def __enter__(self) -> "_StaticServer":
        self.thread.start()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=5)


class SiteTest(unittest.TestCase):
    _tmpdir: tempfile.TemporaryDirectory[str]
    out_dir: Path

    @classmethod
    def setUpClass(cls) -> None:
        cls._tmpdir = tempfile.TemporaryDirectory(prefix="helix-site-test-")
        cls.out_dir = Path(cls._tmpdir.name)
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                str(BUILD_SCRIPT),
                "--out",
                str(cls.out_dir),
                "--strict",
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            cls._tmpdir.cleanup()
            raise AssertionError(
                f"build_site.py failed ({result.returncode}):\n"
                f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
            )

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmpdir.cleanup()

    def test_build_assets_recipes_and_verbatim_demos(self) -> None:
        assets_dir = self.out_dir / "assets"
        for name in CANONICAL_ASSETS:
            path = assets_dir / name
            self.assertTrue(path.is_file(), f"Missing canonical asset: {name}")
            with Image.open(path) as img:
                self.assertEqual(img.format, "WEBP", f"{name} is not WebP")
                img.verify()

        recipes_dir = self.out_dir / "recipes"
        for name in CANONICAL_RECIPES:
            path = recipes_dir / name
            self.assertTrue(path.is_file(), f"Missing recipe: {name}")
            parsed = json.loads(path.read_text(encoding="utf-8"))
            self.assertIsInstance(parsed, dict)

        self.assertEqual(
            _collect_tree_bytes(self.out_dir / "plume"),
            _collect_tree_bytes(PLUME_SRC),
            "Built /plume/ does not match showcase source byte-for-byte",
        )
        self.assertEqual(
            (self.out_dir / "interference" / "index.html").read_bytes(),
            INTERFERENCE_SRC.read_bytes(),
            "Built /interference/index.html does not match source byte-for-byte",
        )
        self.assertTrue((self.out_dir / ".nojekyll").is_file())
        self.assertFalse((SITE_DIR / "assets").exists(), "site/assets/ must not exist")

        for rel in SILENT_SOURCES:
            content = (SITE_DIR / rel).read_text(encoding="utf-8")
            self.assertNotIn("<audio", content.lower(), f"<audio found in {rel}")
            self.assertNotIn("AudioContext", content, f"AudioContext found in {rel}")

        marea_html = (SITE_DIR / "marea" / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("../styles.css", marea_html)
        self.assertNotIn("../app.js", marea_html)

    def test_wcag_contrast_all_three_themes(self) -> None:
        hub_css = (SITE_DIR / "styles.css").read_text(encoding="utf-8")
        themes = {
            "plume": _parse_hex_vars(
                _extract_css_block(hub_css, r':root,\s*html\[data-theme="plume"\]')
            ),
            "marea": _parse_hex_vars(
                _extract_css_block(hub_css, r'html\[data-theme="marea"\]')
            ),
            "interference": _parse_hex_vars(
                _extract_css_block(hub_css, r'html\[data-theme="interference"\]')
            ),
        }

        for name, v in themes.items():
            pairs = (
                ("ink on ground", v["ink"], v["ground"], 4.5),
                ("ink on surface", v["ink"], v["surface"], 4.5),
                ("ink-muted on ground", v["ink-muted"], v["ground"], 4.5),
                ("ink-muted on surface", v["ink-muted"], v["surface"], 4.5),
                ("accent-ink on accent", v["accent-ink"], v["accent"], 4.5),
                ("on-surface-2 on surface-2", v["on-surface-2"], v["surface-2"], 4.5),
                (
                    "on-surface-2-accent on surface-2",
                    v["on-surface-2-accent"],
                    v["surface-2"],
                    4.5,
                ),
                ("accent-2 on ground", v["accent-2"], v["ground"], 4.5),
                ("accent-2 on surface", v["accent-2"], v["surface"], 4.5),
                ("focus on ground", v["focus"], v["ground"], 3.0),
                ("focus on surface", v["focus"], v["surface"], 3.0),
            )
            for label, fg, bg, minimum in pairs:
                ratio = _contrast_ratio(fg, bg)
                self.assertGreaterEqual(
                    ratio,
                    minimum,
                    f"hub[{name}] {label} ({fg} on {bg}) = {ratio:.2f}:1 < {minimum}:1",
                )

        marea_css = (SITE_DIR / "marea" / "marea.css").read_text(encoding="utf-8")
        mv = _parse_hex_vars(_extract_css_block(marea_css, r":root"))
        focus = mv.get("focus", mv["accent"])
        marea_pairs = (
            ("ink on ground", mv["ink"], mv["ground"], 4.5),
            ("ink on surface", mv["ink"], mv["surface"], 4.5),
            ("ink-muted on ground", mv["ink-muted"], mv["ground"], 4.5),
            ("ink-muted on surface", mv["ink-muted"], mv["surface"], 4.5),
            ("accent-ink on accent", mv["accent-ink"], mv["accent"], 4.5),
            ("ground on surface-2", mv["ground"], mv["surface-2"], 4.5),
            ("accent-2 on ground", mv["accent-2"], mv["ground"], 4.5),
            ("accent-2 on surface", mv["accent-2"], mv["surface"], 4.5),
            ("focus on ground", focus, mv["ground"], 3.0),
            ("focus on surface", focus, mv["surface"], 3.0),
        )
        for label, fg, bg, minimum in marea_pairs:
            ratio = _contrast_ratio(fg, bg)
            self.assertGreaterEqual(
                ratio,
                minimum,
                f"marea_studio {label} ({fg} on {bg}) = {ratio:.2f}:1 < {minimum}:1",
            )

    def test_browser_e2e_all_routes_and_reduced_motion(self) -> None:
        chromium = _find_chromium()
        if not chromium:
            self.skipTest("Chromium binary not installed")
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest("playwright python package not installed")

        with tempfile.TemporaryDirectory(prefix="helix-xdg-") as xdg_tmp:
            old_cfg = os.environ.get("XDG_CONFIG_HOME")
            old_cache = os.environ.get("XDG_CACHE_HOME")
            os.environ["XDG_CONFIG_HOME"] = str(Path(xdg_tmp) / "config")
            os.environ["XDG_CACHE_HOME"] = str(Path(xdg_tmp) / "cache")
            try:
                with _StaticServer(self.out_dir) as server, sync_playwright() as p:
                    browser = p.chromium.launch(
                        executable_path=chromium,
                        headless=True,
                        args=[
                            "--disable-crash-reporter",
                            "--use-gl=angle",
                            "--use-angle=swiftshader",
                            "--enable-webgl",
                            "--ignore-gpu-blocklist",
                        ],
                    )
                    try:
                        self._check_hub(browser, server.base_url)
                        self._check_marea(browser, server.base_url)
                        self._check_plume(browser, server.base_url)
                        self._check_interference(browser, server.base_url)
                        self._check_reduced_motion(browser, server.base_url)
                    finally:
                        browser.close()
            finally:
                if old_cfg is None:
                    os.environ.pop("XDG_CONFIG_HOME", None)
                else:
                    os.environ["XDG_CONFIG_HOME"] = old_cfg
                if old_cache is None:
                    os.environ.pop("XDG_CACHE_HOME", None)
                else:
                    os.environ["XDG_CACHE_HOME"] = old_cache

    def _new_tracked_page(
        self,
        browser,
        base_url: str,
        viewport: dict[str, int],
        *,
        reduced_motion: str = "no-preference",
    ):
        context = browser.new_context(viewport=viewport, reduced_motion=reduced_motion)
        page = context.new_page()
        page_errors: list[str] = []
        failed_requests: list[str] = []

        def _handle_route(route) -> None:
            if route.request.url.startswith(base_url):
                route.continue_()
            else:
                route.fulfill(status=200, body="", content_type="text/css")

        page.route("**/*", _handle_route)
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.on(
            "console",
            lambda msg: page_errors.append(f"console.error: {msg.text}")
            if msg.type == "error"
            else None,
        )
        page.on(
            "requestfailed",
            lambda req: (
                failed_requests.append(f"{req.url}: {req.failure}")
                if req.url.startswith(base_url)
                else None
            ),
        )
        page.on(
            "response",
            lambda res: (
                failed_requests.append(f"{res.url}: HTTP {res.status}")
                if res.url.startswith(base_url) and res.status >= 400
                else None
            ),
        )
        return context, page, page_errors, failed_requests

    def _assert_no_overflow(self, page, label: str) -> None:
        dims = page.evaluate(
            "() => ({ scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth })"
        )
        self.assertLessEqual(
            dims["scrollWidth"],
            dims["innerWidth"],
            f"Horizontal overflow on {label}: scrollWidth={dims['scrollWidth']} > innerWidth={dims['innerWidth']}",
        )

    def _assert_clean(self, label: str, page_errors: list[str], failed: list[str]) -> None:
        self.assertEqual(page_errors, [], f"Page errors on {label}: {page_errors}")
        self.assertEqual(failed, [], f"Failed same-origin requests on {label}: {failed}")

    def _check_hub(self, browser, base_url: str) -> None:
        for vp in ({"width": 1440, "height": 900}, {"width": 390, "height": 844}):
            label = f"/ @ {vp['width']}x{vp['height']}"
            context, page, errors, failed = self._new_tracked_page(browser, base_url, vp)
            try:
                page.goto(f"{base_url}/", wait_until="networkidle")
                for key, theme in (("1", "plume"), ("2", "marea"), ("3", "interference")):
                    page.keyboard.press(key)
                    page.wait_for_function(
                        "(t) => document.documentElement.dataset.theme === t",
                        arg=theme,
                    )
                    self._assert_no_overflow(page, f"{label} [{theme}]")

                if vp["width"] == 1440:
                    # Rapid key sequence settles cleanly on plume
                    for key in ("2", "3", "1", "3", "2", "1"):
                        page.keyboard.press(key)
                    page.wait_for_function(
                        "() => document.documentElement.dataset.theme === 'plume'"
                    )
                    page.wait_for_timeout(150)
                    self.assertEqual(
                        page.evaluate("() => document.documentElement.dataset.theme"),
                        "plume",
                    )
                    self.assertIn("PLUME", page.locator("#hud-stage-label").text_content() or "")
                    self.assertEqual(
                        page.locator("#stage-image").get_attribute("src"),
                        "./assets/plume-desktop.webp",
                    )

                    # Arrow navigation inside stage tablist
                    page.locator("#tab-plume").focus()
                    page.keyboard.press("ArrowDown")
                    page.wait_for_function(
                        "() => document.documentElement.dataset.theme === 'marea'"
                    )
                    page.keyboard.press("ArrowUp")
                    page.wait_for_function(
                        "() => document.documentElement.dataset.theme === 'plume'"
                    )

                    # Marea masks toggle
                    mask_toggle = page.locator("#marea-mask-toggle")
                    mask_toggle.click()
                    self.assertEqual(mask_toggle.get_attribute("aria-pressed"), "true")
                    self.assertEqual(
                        page.locator("#marea-overlay-img").get_attribute("src"),
                        "./assets/marea-masks.webp",
                    )

                    # Bench 03 fallback hidden, warp slider & reset
                    fallback_height = page.locator("#interference-fallback").evaluate(
                        "(el) => el.offsetHeight"
                    )
                    self.assertEqual(fallback_height, 0, "Interference fallback should be hidden")
                    warp = page.locator("#contour-warp")
                    warp.fill("2.5")
                    warp.dispatch_event("input")
                    self.assertEqual(
                        page.locator("#contour-warp-value").text_content(),
                        "2.50",
                    )
                    page.locator("#warp-reset").click()
                    self.assertEqual(
                        page.locator("#contour-warp-value").text_content(),
                        "0.60",
                    )

                self._assert_clean(label, errors, failed)
            finally:
                context.close()

    def _check_marea(self, browser, base_url: str) -> None:
        for vp in ({"width": 1440, "height": 900}, {"width": 390, "height": 844}):
            label = f"/marea/ @ {vp['width']}x{vp['height']}"
            context, page, errors, failed = self._new_tracked_page(browser, base_url, vp)
            try:
                page.goto(f"{base_url}/marea/", wait_until="networkidle")
                self._assert_no_overflow(page, label)

                if vp["width"] == 1440:
                    for key, expected_tag in (
                        ("2", "PROTECTED MASKS"),
                        ("3", "+0.6 EV EXPOSURE"),
                        ("1", "SELECTIVE GRADE"),
                    ):
                        page.keyboard.press(key)
                        self.assertEqual(
                            page.locator("#stage-tag-right").text_content(),
                            expected_tag,
                        )

                    slider = page.locator("#compare-range")
                    slider.fill("75")
                    slider.dispatch_event("input")
                    self.assertEqual(page.locator("#compare-output").text_content(), "75%")
                    split_val = page.locator("#compare-stage").evaluate(
                        "(el) => el.style.getPropertyValue('--split')"
                    )
                    self.assertEqual(split_val.strip(), "75%")

                    # Poster layer click pins reticle
                    page.locator('.layer-item[data-layer="4"]').click()
                    reticle_hidden = page.locator("#poster-reticle").evaluate(
                        "(el) => el.hidden"
                    )
                    self.assertFalse(reticle_hidden)
                    self.assertIn(
                        "04",
                        page.locator("#poster-reticle-label").text_content() or "",
                    )

                    # All 4 JSON recipes load live
                    for tab_id, filename in (
                        ("#rtab-edit", "marea-edit.json"),
                        ("#rtab-masks", "marea-masks-viz.json"),
                        ("#rtab-gain", "marea-gain.json"),
                        ("#rtab-poster", "marea-poster.json"),
                    ):
                        page.locator(tab_id).click()
                        page.wait_for_function(
                            "() => document.getElementById('recipe-status').textContent === 'Loaded live'"
                        )
                        code_text = page.locator("#recipe-code").text_content() or ""
                        parsed = json.loads(code_text)
                        self.assertIsInstance(parsed, dict, f"Invalid JSON for {filename}")

                self._assert_clean(label, errors, failed)
            finally:
                context.close()

    def _check_plume(self, browser, base_url: str) -> None:
        for vp in ({"width": 1440, "height": 900}, {"width": 390, "height": 844}):
            label = f"/plume/ @ {vp['width']}x{vp['height']}"
            context, page, errors, failed = self._new_tracked_page(browser, base_url, vp)
            try:
                page.goto(f"{base_url}/plume/", wait_until="networkidle")
                self._assert_no_overflow(page, label)

                if vp["width"] == 1440:
                    page.locator('input[name="view"][value="fins"]').check()
                    self.assertTrue(page.locator("p .fins").is_visible())
                    self.assertFalse(page.locator("p .scales").is_visible())

                    page.locator('input[name="view"][value="scales"]').check()
                    self.assertTrue(page.locator("p .scales").is_visible())
                    self.assertFalse(page.locator("p .fins").is_visible())

                self._assert_clean(label, errors, failed)
            finally:
                context.close()

    def _check_interference(self, browser, base_url: str) -> None:
        for vp in ({"width": 1440, "height": 900}, {"width": 390, "height": 844}):
            label = f"/interference/ @ {vp['width']}x{vp['height']}"
            context, page, errors, failed = self._new_tracked_page(browser, base_url, vp)
            try:
                page.goto(f"{base_url}/interference/", wait_until="networkidle")
                self._assert_no_overflow(page, label)
                self.assertTrue(
                    page.locator("#save").is_enabled(),
                    "#save button should be enabled on /interference/",
                )
                self._assert_clean(label, errors, failed)
            finally:
                context.close()

    def _check_reduced_motion(self, browser, base_url: str) -> None:
        label = "/ @ 1440x900 (reduced motion)"
        context, page, errors, failed = self._new_tracked_page(
            browser,
            base_url,
            {"width": 1440, "height": 900},
            reduced_motion="reduce",
        )
        try:
            page.goto(f"{base_url}/", wait_until="networkidle")
            page.keyboard.press("2")
            self.assertEqual(
                page.evaluate("() => document.documentElement.dataset.theme"),
                "marea",
            )
            page.keyboard.press("3")
            self.assertEqual(
                page.evaluate("() => document.documentElement.dataset.theme"),
                "interference",
            )
            page.keyboard.press("1")
            self.assertEqual(
                page.evaluate("() => document.documentElement.dataset.theme"),
                "plume",
            )
            self._assert_no_overflow(page, label)
            self._assert_clean(label, errors, failed)
        finally:
            context.close()


if __name__ == "__main__":
    unittest.main()
