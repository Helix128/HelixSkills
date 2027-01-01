#!/usr/bin/env python3
"""Return success only when exact locked Tk/display/capture runtime is available."""

import hashlib
import json
from pathlib import Path
import platform
import shutil
import sys
import tkinter as tk

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
lock = json.loads((HERE / "dependencies.lock.json").read_text(encoding="utf-8"))
expected = {item["name"]: item["version"] for item in lock["dependencies"]}
errors = []
if platform.python_version() != expected["cpython"]:
    errors.append(f"Python {platform.python_version()} != locked {expected['cpython']}")
try:
    root = tk.Tk()
    patchlevel = root.tk.call("info", "patchlevel")
    root.destroy()
    if patchlevel != expected["tkinter-tcl-tk"]:
        errors.append(f"Tcl/Tk patchlevel {patchlevel} != locked {expected['tkinter-tcl-tk']}")
except tk.TclError as exc:
    errors.append(f"native display unavailable: {exc}")
try:
    from PIL import Image
except (ImportError, OSError) as exc:
    errors.append(f"local PNG inspection backend unavailable: {exc}")
if not shutil.which("import"):
    errors.append("local ImageMagick import window-capture command unavailable")
print(json.dumps({"native_probe": "available" if not errors else "unavailable", "python": platform.python_version(), "tk": tk.TkVersion, "errors": errors}))
raise SystemExit(1 if errors else 0)
