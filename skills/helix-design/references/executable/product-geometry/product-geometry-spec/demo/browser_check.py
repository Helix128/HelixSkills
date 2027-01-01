#!/usr/bin/env python3
"""Optional real Chromium/WebDriver smoke for the original K3 specification."""
from __future__ import annotations

import argparse
import base64
import hashlib
import http.client
import json
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import struct

HERE = Path(__file__).resolve().parent


class Browser:
    def __init__(self, driver, chromium, log):
        self.driver = driver
        self.chromium = chromium
        self.log_path = Path(log)
        self.log = self.log_path.open("wb")
        with socket.create_server(("127.0.0.1", 0)) as listener:
            self.port = listener.getsockname()[1]
        self.process = subprocess.Popen(
            [driver, f"--port={self.port}", "--allowed-ips=127.0.0.1", "--log-level=WARNING"],
            stdout=self.log, stderr=subprocess.STDOUT,
        )
        for _ in range(80):
            if self.process.poll() is not None:
                raise RuntimeError(f"ChromeDriver exited: {self.log_path.read_text(errors='replace')[-1000:]}")
            try:
                self.raw("GET", "/status")
                break
            except OSError:
                time.sleep(0.05)
        else:
            raise RuntimeError("ChromeDriver did not become ready")
        value = self.raw("POST", "/session", {"capabilities": {"alwaysMatch": {
            "browserName": "chrome",
            "goog:chromeOptions": {"binary": chromium, "args": [
                "--headless=new", "--no-sandbox", "--disable-gpu", "--disable-background-networking",
                "--no-proxy-server", "--window-size=1440,900",
            ]},
        }}})
        self.session = value["sessionId"]

    def close(self):
        if hasattr(self, "session"):
            self.raw("DELETE", f"/session/{self.session}")
        self.process.terminate()
        try:
            self.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait(timeout=5)
        self.log.close()

    def raw(self, method, path, payload=None):
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=40)
        connection.request(method, path, body=body, headers={"Content-Type": "application/json"})
        response = connection.getresponse()
        data = response.read()
        connection.close()
        decoded = json.loads(data.decode("utf-8")) if data else {}
        if response.status >= 400:
            raise AssertionError(f"WebDriver {method} {path}: {response.status}: {decoded}")
        return decoded.get("value")

    def request(self, method, suffix, payload=None):
        return self.raw(method, f"/session/{self.session}{suffix}", payload)

    def execute(self, script):
        return self.request("POST", "/execute/sync", {"script": script, "args": []})

    def open(self, name, width=1440, height=900):
        self.request("POST", "/window/rect", {"width": width, "height": height, "x": 0, "y": 0})
        self.request("POST", "/url", {"url": (HERE / name).as_uri()})
        for _ in range(80):
            if self.execute("return Boolean(window.PRODUCT_SPEC_VIEW && document.querySelector('#spec-rows').children.length === 7)"):
                return
            time.sleep(0.05)
        raise AssertionError(f"{name} did not bind seven measured rows")

    def click(self, selector):
        value = self.request("POST", "/element", {"using": "css selector", "value": selector})
        element_id = value["element-6066-11e4-a52e-4f735466cecf"]
        self.request("POST", f"/element/{element_id}/click", {})

    def capture(self, path):
        value = self.request("GET", "/screenshot")
        data = base64.b64decode(value)
        if data[:8] != b"\x89PNG\r\n\x1a\n" or len(data) < 24:
            raise AssertionError("browser capture is not a nonempty PNG")
        width, height = struct.unpack(">II", data[16:24])
        path.write_bytes(data)
        return {"path": path.name, "bytes": len(data), "width": width, "height": height, "sha256": hashlib.sha256(data).hexdigest()}


def probe_driver_ready(driver, temp):
    """Distinguish unavailable local WebDriver control from a later page/runtime failure."""
    with socket.create_server(("127.0.0.1", 0)) as listener:
        port = listener.getsockname()[1]
    log_path = Path(temp) / "probe.log"
    with log_path.open("wb") as log:
        process = subprocess.Popen([driver, f"--port={port}", "--allowed-ips=127.0.0.1", "--log-level=WARNING"], stdout=log, stderr=subprocess.STDOUT)
        try:
            for _ in range(80):
                if process.poll() is not None:
                    return False, "ChromeDriver exited during readiness probe"
                try:
                    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=1)
                    connection.request("GET", "/status")
                    response = connection.getresponse()
                    data = response.read()
                    connection.close()
                    if response.status == 200 and json.loads(data.decode("utf-8")).get("value", {}).get("ready") is True:
                        return True, "local WebDriver readiness passed"
                except (OSError, ValueError):
                    time.sleep(0.05)
            return False, "local WebDriver readiness unavailable in this runtime/network namespace"
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


def probe():
    driver, chromium = shutil.which("chromedriver"), shutil.which("chromium")
    if not driver or not chromium:
        print(json.dumps({"state": "unavailable", "reason": "matching ChromeDriver and Chromium are both required"}))
        return 3
    driver_version = subprocess.run([driver, "--version"], capture_output=True, text=True, timeout=10, check=False)
    browser_version = subprocess.run([chromium, "--version"], capture_output=True, text=True, timeout=10, check=False)
    if driver_version.returncode or browser_version.returncode:
        print(json.dumps({"state": "unavailable", "reason": "browser version probe failed"}))
        return 3
    with tempfile.TemporaryDirectory(prefix="k3-browser-probe-") as temp:
        ready, reason = probe_driver_ready(driver, temp)
    if not ready:
        print(json.dumps({"state": "unavailable", "reason": reason}))
        return 3
    print(json.dumps({"state": "available", "reason": reason, "driver": driver_version.stdout.strip(), "browser": browser_version.stdout.strip()}))
    return 0


def metrics():
    return """
      const viewport = document.getElementById('drawing-viewport');
      const table = document.querySelector('.table-scroll');
      const note = document.getElementById('inspection-note');
      const part = document.getElementById('part-section');
      return {
        pageWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth, innerHeight: window.innerHeight,
        rows: document.getElementById('spec-rows').children.length,
        order: Array.from(document.getElementById('comparison').children).map(x => x.id),
        variant: window.PRODUCT_SPEC_VIEW.state().variant_id,
        viewBox: document.querySelector('#drawing-canvas svg').getAttribute('viewBox'),
        drawingScale: document.querySelector('#drawing-canvas svg').getAttribute('data-drawing-scale'),
        figureStyle: getComputedStyle(document.querySelector('td.numeric')).fontVariantNumeric,
        noteLength: note.textContent.length, expectedNoteLength: window.PRODUCT_SPEC_VIEW.state().notes.inspection.length,
        zoom: viewport.dataset.zoom, zoomOverflow: viewport.scrollWidth > viewport.clientWidth,
        partMarkup: part.outerHTML,
        svgVariant: document.querySelector('#drawing-canvas svg').getAttribute('data-variant'),
        capHeight: document.querySelector('[data-primitive="cap-section-width"]').getAttribute('height'),
        tableOverflow: table.scrollWidth > table.clientWidth,
        horizontalRegions: [viewport.getAttribute('tabindex'), table.getAttribute('tabindex')]
      };
    """


def check_layout(browser, name, expected_order, output_root):
    checks = []
    suffix = Path(name).stem
    browser.open(name)
    initial = browser.execute(metrics())
    assert initial["rows"] == 7 and initial["order"] == expected_order, initial
    assert initial["variant"] == "standard" and initial["viewBox"] == "0 0 180 120" and initial["drawingScale"] == "4:1", initial
    assert initial["noteLength"] == initial["expectedNoteLength"] and initial["noteLength"] >= 250, initial
    assert "tabular-nums" in initial["figureStyle"], initial
    assert initial["pageWidth"] <= initial["innerWidth"] + 1, initial
    checks.append({"check": f"{suffix}-wide-semantics", "state": "pass", "metrics": {k: v for k, v in initial.items() if k != "partMarkup"}})

    browser.click('button[data-variant="low"]')
    low = browser.execute("return {status: document.getElementById('selection-status').textContent, h: window.PRODUCT_SPEC_VIEW.state().dimensions.find(x => x.id === 'cap-height').display, t: window.PRODUCT_SPEC_VIEW.state().dimensions.find(x => x.id === 'stem-travel').display, svgHeight: document.querySelector('[data-primitive=\"cap-section-width\"]').getAttribute('height'), pressed: document.querySelector('button[data-variant=\"low\"]').getAttribute('aria-pressed')};")
    assert low["h"] == "6.00 +0.10/−0.00 mm" and low["t"] == "2.40 +0.15/−0.05 mm", low
    assert low["svgHeight"] == "24" and low["pressed"] == "true" and "6.00" in low["status"], low
    checks.append({"check": f"{suffix}-low-selection", "state": "pass", "observed": low})

    before = browser.execute("return document.getElementById('part-section').outerHTML")
    browser.click('button[data-zoom="200"]')
    zoomed = browser.execute(metrics())
    assert zoomed["zoom"] == "200" and zoomed["partMarkup"] == before and zoomed["viewBox"] == "0 0 180 120", zoomed
    browser.request("POST", "/window/rect", {"width": 390, "height": 844, "x": 0, "y": 0})
    narrow = browser.execute(metrics())
    assert narrow["pageWidth"] <= narrow["innerWidth"] + 1, narrow
    assert narrow["zoomOverflow"] and narrow["tableOverflow"] and narrow["horizontalRegions"] == ["0", "0"], narrow
    access = browser.execute("""
      const drawing = document.getElementById('drawing-viewport');
      drawing.scrollLeft = drawing.scrollWidth;
      const projection = document.querySelector('[data-role="adjacent-centre-projection"]').getBoundingClientRect();
      const db = drawing.getBoundingClientRect();
      const table = document.querySelector('.table-scroll'); table.scrollLeft = table.scrollWidth;
      const last = document.querySelector('#spec-rows tr:last-child td:last-child').getBoundingClientRect();
      const tb = table.getBoundingClientRect();
      return {drawingEndVisible: projection.right <= db.right + 2 && projection.right >= db.left,
        lastRoleVisible: last.right <= tb.right + 2 && last.left >= tb.left,
        drawingScroll: drawing.scrollLeft, tableScroll: table.scrollLeft};
    """)
    assert all(access.values()), access
    checks.append({"check": f"{suffix}-390px-200-zoom-and-long-content", "state": "pass", "metrics": {k: v for k, v in narrow.items() if k != "partMarkup"}, "access": access})

    browser.click('button[data-variant="extended"]')
    extended = browser.execute("return {h: window.PRODUCT_SPEC_VIEW.state().dimensions.find(x => x.id === 'cap-height').display, svgHeight: document.querySelector('[data-primitive=\"cap-section-width\"]').getAttribute('height'), markup: document.getElementById('part-section').outerHTML};")
    assert extended["h"] == "10.00 +0.10/−0.00 mm" and extended["svgHeight"] == "40", extended
    browser.execute("document.getElementById('drawing').scrollIntoView({block: 'start'}); return true;")
    browser.capture(output_root / f"{suffix}-390-extended-200.png")
    checks.append({"check": f"{suffix}-extended-selection", "state": "pass", "observed": {k: v for k, v in extended.items() if k != "markup"}})

    browser.request("POST", "/window/rect", {"width": 1440, "height": 900, "x": 0, "y": 0})
    browser.click('button[data-zoom="100"]')
    browser.click('button[data-variant="standard"]')
    capture = browser.capture(output_root / f"{suffix}-1440-standard.png")
    checks.append({"check": f"{suffix}-real-capture", "state": "pass", "capture": capture, "evidence_limit": "A capture exists; independent visual quality requires direct image inspection."})
    return checks


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--probe", action="store_true")
    parser.add_argument("--output-root", type=Path)
    args = parser.parse_args(argv)
    if args.probe:
        raise SystemExit(probe())
    if not args.output_root:
        parser.error("--output-root is required for browser smoke")
    args.output_root.mkdir(parents=True, exist_ok=True)
    driver, chromium = shutil.which("chromedriver"), shutil.which("chromium")
    if not driver or not chromium:
        parser.exit(3, "matching ChromeDriver and Chromium are required\n")
    with tempfile.TemporaryDirectory(prefix="k3-browser-driver-") as temp:
        browser = None
        try:
            browser = Browser(driver, chromium, Path(temp) / "chromedriver.log")
            checks = check_layout(browser, "index.html", ["specification", "drawing"], args.output_root)
            checks += check_layout(browser, "geometry-led.html", ["drawing", "specification"], args.output_root)
            captures = []
            for path in sorted(args.output_root.glob("*.png")):
                data = path.read_bytes()
                width, height = struct.unpack(">II", data[16:24])
                captures.append({"path": path.name, "bytes": len(data), "width": width, "height": height, "sha256": hashlib.sha256(data).hexdigest()})
            report = {
                "check_id": "browser-product-geometry-spec", "state": "pass",
                "runtime": {"driver": driver, "chromium": chromium},
                "checks": checks, "captures": captures,
                "screen_reader_status": "not_run; DOM semantics and keyboard/click actions are not screen-reader evidence",
                "visual_status": "captured_not_independently_reviewed; generated PNGs are real browser output, not manufactured evidence",
            }
            (args.output_root / "browser-report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            print(json.dumps(report, indent=2, sort_keys=True))
        finally:
            if browser:
                browser.close()


if __name__ == "__main__":
    main()
