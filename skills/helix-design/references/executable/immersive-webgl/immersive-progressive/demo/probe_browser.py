#!/usr/bin/env python3
"""Probe a real WebGL2 context; do not equate an installed browser with GPU availability."""

import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
from browser_driver import BrowserSession, BrowserUnavailable


def main():
    try:
        browser = BrowserSession()
    except (BrowserUnavailable, OSError, RuntimeError) as exc:
        print(json.dumps({"webgl_probe": "unavailable", "reason": str(exc)}))
        return 1
    try:
        browser.open(HERE / "index.html")
        result = browser.execute("""
          const canvas=document.createElement('canvas');
          const gl=canvas.getContext('webgl2');
          if(!gl)return {available:false};
          const ext=gl.getExtension('WEBGL_debug_renderer_info');
          return {available:true,vendor:gl.getParameter(gl.VENDOR),renderer:gl.getParameter(gl.RENDERER),version:gl.getParameter(gl.VERSION),unmasked_renderer:ext?gl.getParameter(ext.UNMASKED_RENDERER_WEBGL):null};
        """)
        result.update({"chromium": browser.chromium_version, "chromedriver": browser.driver_version})
        if not result["available"]:
            result["webgl_probe"] = "unavailable"
            print(json.dumps(result))
            return 1
        result["webgl_probe"] = "available"
        print(json.dumps(result))
        return 0
    except Exception as exc:
        print(json.dumps({"webgl_probe": "unavailable", "reason": str(exc)}))
        return 1
    finally:
        browser.close()


if __name__ == "__main__":
    raise SystemExit(main())
