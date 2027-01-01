#!/usr/bin/env python3
"""Minimal local WebDriver transport for original Chromium scene evidence."""

import base64
import http.client
import json
from pathlib import Path
import shutil
import socket
import subprocess
import time


class BrowserUnavailable(RuntimeError):
    pass


class BrowserSession:
    def __init__(self, extra_args=None):
        self.chromium = shutil.which("chromium")
        self.driver = shutil.which("chromedriver")
        if not self.chromium or not self.driver:
            raise BrowserUnavailable("chromium and chromedriver must already be installed")
        chromium_version = subprocess.run([self.chromium, "--version"], capture_output=True, text=True, timeout=10, check=False)
        driver_version = subprocess.run([self.driver, "--version"], capture_output=True, text=True, timeout=10, check=False)
        self.chromium_version = chromium_version.stdout.strip()
        self.driver_version = driver_version.stdout.strip()
        if chromium_version.returncode or driver_version.returncode:
            raise BrowserUnavailable("browser version probes failed")
        chromium_major = self.chromium_version.split()[1].split(".")[0]
        driver_major = self.driver_version.split()[1].split(".")[0]
        if chromium_major != driver_major:
            raise BrowserUnavailable(f"browser/driver major mismatch: {chromium_major}/{driver_major}")
        self.temp = __import__("tempfile").TemporaryDirectory(prefix="calder-chromedriver-")
        self.log = (Path(self.temp.name) / "driver.log").open("wb")
        listener = socket.SocketType(socket.AF_INET, socket.SOCK_STREAM)
        try:
            listener.bind(("127.0.0.1", 0))
            self.port = listener.getsockname()[1]
        finally:
            listener.close()
        self.process = subprocess.Popen([self.driver, f"--port={self.port}", "--allowed-ips=127.0.0.1", "--log-level=WARNING"], stdout=self.log, stderr=subprocess.STDOUT)
        self.session = None
        try:
            for _ in range(100):
                if self.process.poll() is not None:
                    raise BrowserUnavailable("ChromeDriver exited before accepting local sessions")
                try:
                    self.raw("GET", "/status")
                    break
                except OSError:
                    time.sleep(0.05)
            else:
                raise BrowserUnavailable("ChromeDriver status probe timed out")
            arguments = [
                "--headless=new", "--no-sandbox", "--disable-background-networking",
                "--no-proxy-server", "--no-first-run", "--disable-default-apps",
                "--window-size=1440,1000", "--force-device-scale-factor=1",
                "--enable-unsafe-swiftshader",
            ] + list(extra_args or [])
            value = self.raw("POST", "/session", {"capabilities": {"alwaysMatch": {
                "browserName": "chrome",
                "goog:chromeOptions": {"binary": self.chromium, "args": arguments},
                "goog:loggingPrefs": {"browser": "ALL"},
            }}})
            self.session = value["sessionId"]
        except Exception:
            self.close()
            raise

    def raw(self, method, path, payload=None):
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        scheme = "http" + "://"
        del scheme  # WebDriver is local-only; no page/renderer URL is constructed here.
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=40)
        try:
            connection.request(method, path, body=body, headers={"Content-Type": "application/json"})
            response = connection.getresponse()
            raw = response.read()
            decoded = json.loads(raw.decode("utf-8")) if raw else {}
        finally:
            connection.close()
        if response.status >= 400 or (isinstance(decoded.get("value"), dict) and decoded["value"].get("error")):
            raise RuntimeError(f"WebDriver {method} {path}: {response.status}: {decoded}")
        return decoded.get("value")

    def request(self, method, suffix, payload=None):
        if not self.session:
            raise RuntimeError("browser session is not active")
        return self.raw(method, f"/session/{self.session}{suffix}", payload)

    def execute(self, script, *args):
        return self.request("POST", "/execute/sync", {"script": script, "args": list(args)})

    def execute_async(self, script, *args):
        return self.request("POST", "/execute/async", {"script": script, "args": list(args)})

    def open(self, path):
        self.request("POST", "/url", {"url": Path(path).resolve().as_uri()})
        for _ in range(100):
            if self.execute("return document.readyState") == "complete":
                return
            time.sleep(0.05)
        raise RuntimeError("local document did not reach readyState=complete")

    def viewport(self, width, height):
        self.request("POST", "/window/rect", {"width": width, "height": height, "x": 0, "y": 0})

    def reduced(self, enabled=True):
        self.request("POST", "/chromium/send_command_and_get_result", {"cmd": "Emulation.setEmulatedMedia", "params": {"features": [{"name": "prefers-reduced-motion", "value": "reduce" if enabled else "no-preference"}]}})

    def key(self, key):
        active = self.request("GET", "/element/active")
        element = active["element-6066-11e4-a52e-4f735466cecf"]
        self.request("POST", f"/element/{element}/value", {"text": key})

    def screenshot(self, path, full=False):
        if full:
            metrics = self.execute("return {width:document.documentElement.scrollWidth,height:document.documentElement.scrollHeight}")
            self.request("POST", "/chromium/send_command_and_get_result", {"cmd": "Emulation.setDeviceMetricsOverride", "params": {"width": metrics["width"], "height": metrics["height"], "deviceScaleFactor": 1, "mobile": False}})
        data = self.request("GET", "/screenshot")
        Path(path).write_bytes(base64.b64decode(data))
        if full:
            self.request("POST", "/chromium/send_command_and_get_result", {"cmd": "Emulation.clearDeviceMetricsOverride", "params": {}})

    def logs(self):
        try:
            return self.request("POST", "/log", {"type": "browser"})
        except RuntimeError as exc:
            return [{"level": "UNAVAILABLE", "message": str(exc)}]

    def close(self):
        try:
            if getattr(self, "session", None):
                self.raw("DELETE", f"/session/{self.session}")
                self.session = None
        finally:
            process = getattr(self, "process", None)
            if process is not None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)
            log = getattr(self, "log", None)
            if log is not None:
                log.close()
            temp = getattr(self, "temp", None)
            if temp is not None:
                temp.cleanup()
