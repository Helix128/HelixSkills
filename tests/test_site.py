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
import zipfile

from PIL import Image, ImageChops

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
    "tidal.webp",
    "frame-study.webp",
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
    "tidal/index.html",
    "tidal/tidal.js",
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

    def test_last_train_frames_and_recipes(self) -> None:
        motion = self.out_dir / "motion"
        metadata = json.loads((motion / "steps.json").read_text(encoding="utf-8"))
        self.assertIn("ImageGen", metadata["source"]["provenance"])
        self.assertIn("GrabCut", metadata["steps"][2]["selection"]["label"])
        self.assertIn("wand", metadata["steps"][4]["selection"]["label"])
        self.assertEqual(len(metadata["steps"][4]["guides"]["points"]), 7)
        self.assertEqual(metadata["steps"][2]["guides"]["image"], "depth.webp")
        last = len(metadata["steps"]) - 1
        self.assertEqual(last, 8)
        dimensions = (metadata["width"], metadata["height"])
        for name in [f"photo-{i}.webp" for i in range(last + 1)] + [f"mask-{i}.webp" for i in range(1, last + 1)]:
            with Image.open(motion / name) as image:
                self.assertEqual(image.size, dimensions)
                self.assertEqual(image.format, "WEBP")
                image.verify()
        with zipfile.ZipFile(motion / "motion-study.zip") as recipes:
            self.assertIsNone(recipes.testzip())
            self.assertIn("source.jpg", recipes.namelist())
            for i in range(last + 1):
                recipe = json.loads(recipes.read(f"step-{i}.json"))
                self.assertEqual(recipe["size"], list(dimensions))
                if i:
                    self.assertIn(f"mask-{i}.png", recipes.namelist())
            for name in ("selection-stripe.json", "selection-train.json", "selection-train.png", "depth.png"):
                self.assertIn(name, recipes.namelist())
            with tempfile.TemporaryDirectory(prefix="last-train-download-") as folder:
                work = Path(folder)
                recipes.extractall(work)
                luma = REPO_ROOT / "skills" / "helix-luma" / "scripts" / "luma.py"
                for args in (
                    ["mask", "selection-stripe.json", "stripe.png"],
                    ["render", f"step-{last}.json", "final.png", "--backend", "cpu"],
                ):
                    result = subprocess.run([sys.executable, "-B", str(luma), *args],
                                            cwd=work, capture_output=True, text=True, timeout=90)
                    self.assertEqual(result.returncode, 0, result.stderr)
                for paths, mode in (
                    ((work / "stripe.png", work / "mask-4.png"), "L"),
                    ((work / "final.png", motion / f"photo-{last}.webp"), "RGB"),
                ):
                    with Image.open(paths[0]) as reproduced, Image.open(paths[1]) as reference:
                        difference = ImageChops.difference(reproduced.convert(mode), reference.convert(mode))
                        self.assertIsNone(difference.getbbox())

        for i in range(1, last + 1):
            with Image.open(motion / f"photo-{i - 1}.webp") as previous, \
                 Image.open(motion / f"photo-{i}.webp") as current, \
                 Image.open(motion / f"mask-{i}.webp") as mask:
                changed = ImageChops.difference(previous.convert("RGB"), current.convert("RGB"))
                outside = mask.convert("L").point(lambda value: 0 if value else 255)
                self.assertIsNotNone(changed.getbbox())
                self.assertIsNone(Image.composite(changed, Image.new("RGB", dimensions), outside).getbbox())

    def test_amoled_contrast(self) -> None:
        css = (SITE_DIR / "styles.css").read_text(encoding="utf-8")
        colors = _parse_hex_vars(_extract_css_block(css, r":root"))
        self.assertEqual(colors["paper"], "#000000")
        for fg, bg, minimum in (
            ("ink", "paper", 4.5),
            ("muted", "paper", 4.5),
            ("action-ink", "accent", 4.5),
            ("accent", "paper", 3),
            ("rule", "paper", 3),
        ):
            self.assertGreaterEqual(_contrast_ratio(colors[fg], colors[bg]), minimum, f"{fg} on {bg}")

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
                        self._check_last_train(browser, server.base_url)
                        self._check_tidal(browser, server.base_url)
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
        for viewport in ({"width": 1440, "height": 900}, {"width": 390, "height": 844}):
            context, page, errors, failed = self._new_tracked_page(browser, base_url, viewport)
            try:
                page.goto(f"{base_url}/", wait_until="networkidle")
                page.keyboard.press("2")
                self.assertEqual(page.locator("#demo-link").get_attribute("href"), "./marea/")
                page.keyboard.press("ArrowRight")
                self.assertTrue(page.locator('[data-image="tidal"]').is_visible())
                self.assertEqual(page.locator("#demo-link").get_attribute("href"), "./tidal/")
                for key in ("1", "3", "2", "1"):
                    page.keyboard.press(key)
                self.assertEqual(page.locator('[data-demo="plume"]').get_attribute("aria-pressed"), "true")
                self.assertEqual(page.locator("#demo-link").get_attribute("href"), "./plume/")
                page.locator("#copy-install").click()
                page.wait_for_function("document.querySelector('#install-status').textContent.length > 0")
                self.assertRegex(page.locator("#install-status").inner_text(), "copied|selected")
                self._assert_no_overflow(page, "hub")
                self._assert_clean("hub", errors, failed)
            finally:
                context.close()

    def _check_last_train(self, browser, base_url: str) -> None:
        for viewport in ({"width": 1440, "height": 900}, {"width": 390, "height": 844}, {"width": 320, "height": 760}):
            context, page, errors, failed = self._new_tracked_page(browser, base_url, viewport)
            try:
                page.goto(f"{base_url}/marea/", wait_until="networkidle")
                step_history = json.loads((self.out_dir / "motion" / "steps.json").read_text(encoding="utf-8"))["steps"]
                last = len(step_history) - 1
                page.wait_for_function(f"document.querySelector('#after').src.endsWith('photo-{last}.webp')")
                page.locator('[data-step="0"]').press("Enter")
                page.wait_for_function("document.querySelector('#after').src.endsWith('photo-0.webp')")
                for i in range(1, last + 1):
                    page.locator("#step-next").click()
                    page.wait_for_function(f"document.querySelector('#after').src.endsWith('photo-{i}.webp')")
                self.assertEqual(page.locator("#step-count").inner_text(), f"{last:02d} / {last:02d}")
                self.assertEqual(page.locator("#step-next").is_disabled(), True)
                page.locator("#original-reference").click()
                page.wait_for_function("document.querySelector('#before').src.endsWith('photo-0.webp')")
                page.locator("#split").press("End")
                self.assertEqual(page.locator("#split").get_attribute("aria-valuetext"), "100% original")
                page.locator("#mask-toggle").click()
                page.locator("#mask").wait_for(state="visible")
                self.assertTrue(page.locator("#mask").get_attribute("src").endswith(f"mask-{last}.webp"))
                page.locator("#mask-toggle").click()
                page.locator("#after").wait_for(state="visible")
                page.locator('[data-step="2"]').click()
                page.wait_for_function("document.querySelector('#after').src.endsWith('photo-2.webp')")
                self.assertEqual(page.locator("#step-title").inner_text(), step_history[2]["name"])
                self.assertIn("GrabCut", page.locator("#step-selection").inner_text())
                page.get_by_role("button", name="View depth map").click()
                page.locator('#guide-source[src$="/depth.webp"]').wait_for(state="visible")
                page.locator('[data-step="4"]').click()
                page.wait_for_function("document.querySelector('#after').src.endsWith('photo-4.webp')")
                self.assertIn("Color wand", page.locator("#step-selection").inner_text())
                page.locator("#guide-toggle").click()
                page.locator("#guide-source").wait_for(state="visible")
                self.assertEqual(page.locator("#guides circle").count(), 7)
                page.locator("#mask-toggle").click()
                page.locator("#mask").wait_for(state="visible")
                self.assertFalse(page.locator("#guides").is_visible())
                self.assertTrue(page.locator("#mask").get_attribute("src").endswith("mask-4.webp"))
                self._assert_no_overflow(page, "Last Train")
                self._assert_clean("Last Train", errors, failed)
            finally:
                context.close()

    def _check_tidal(self, browser, base_url: str) -> None:
        for viewport in ({"width": 1440, "height": 900}, {"width": 390, "height": 844}):
            context, page, errors, failed = self._new_tracked_page(browser, base_url, viewport)
            try:
                page.goto(f"{base_url}/tidal/", wait_until="networkidle")
                page.locator("#atlas-canvas").wait_for(state="visible")
                page.locator("#toggle-motion").click()
                self.assertEqual(page.locator("#toggle-motion").get_attribute("aria-pressed"), "true")
                source = page.locator("#source-x")
                old = source.input_value()
                source.press("ArrowRight")
                self.assertEqual(source.input_value(), str(int(old) + 1))
                page.locator('input[name="depth"][value="full"]').check()
                self._assert_no_overflow(page, "Tidal Atlas")
                self._assert_clean("Tidal Atlas", errors, failed)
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
        viewport = {"width": 1440, "height": 900}
        context, page, errors, failed = self._new_tracked_page(
            browser, base_url, viewport, reduced_motion="reduce"
        )
        try:
            page.goto(f"{base_url}/", wait_until="networkidle")
            page.keyboard.press("2")
            self.assertTrue(page.locator('[data-image="motion"]').is_visible())
            self.assertEqual(page.locator("#preview").evaluate("(el) => el.getAnimations({subtree:true}).length"), 0)
            page.locator("#demo-link").click()
            page.wait_for_function("document.querySelector('#step-count').textContent === '08 / 08'")
            page.locator('[data-step="0"]').click()
            page.wait_for_function("document.querySelector('#after').src.endsWith('photo-0.webp')")
            page.locator("#step-next").click()
            page.wait_for_function("document.querySelector('#after').src.endsWith('photo-1.webp')")
            self.assertEqual(page.locator(".outgoing").count(), 0)
            page.wait_for_load_state("networkidle")
            page.goto(f"{base_url}/tidal/", wait_until="networkidle")
            self.assertEqual(page.locator("#toggle-motion").get_attribute("aria-pressed"), "true")
            self._assert_clean("reduced motion", errors, failed)
        finally:
            context.close()
        context = browser.new_context(viewport=viewport, java_script_enabled=False)
        try:
            page = context.new_page()
            page.goto(f"{base_url}/tidal/", wait_until="networkidle")
            self.assertTrue(page.locator("#atlas-fallback").is_visible())
            self.assertTrue(page.locator("#toggle-motion").is_disabled())
        finally:
            context.close()


if __name__ == "__main__":
    unittest.main()
