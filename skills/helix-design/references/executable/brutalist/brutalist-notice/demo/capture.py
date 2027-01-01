#!/usr/bin/env python3
"""Optional pinned Rsvg capture; deterministic core verification does not need it."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import struct
import sys

HERE = Path(__file__).resolve().parent
EXPECTED = HERE.parent / "expected"
TOOL_VERSION = "rsvg-convert version 2.63.5"
CAPTURES = {
    "raw-full.png": ("raw-stack", 960, 1360),
    "neo-full.png": ("neo-grid", 960, 1360),
    "raw-thumbnail.png": ("raw-stack", 240, 340),
    "neo-thumbnail.png": ("neo-grid", 240, 340),
}


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def probe():
    executable = shutil.which("rsvg-convert")
    if not executable:
        print(json.dumps({"state": "unavailable", "reason": "rsvg-convert not found"}))
        return 3
    completed = subprocess.run([executable, "--version"], capture_output=True, text=True, timeout=10, check=False)
    first_line = completed.stdout.splitlines()[0] if completed.stdout.splitlines() else ""
    families = {}
    for generic in ("sans-serif", "monospace"):
        result = subprocess.run(["fc-match", "-f", "%{family}", generic], capture_output=True, text=True, timeout=10, check=False)
        families[generic] = result.stdout.strip()
    if first_line != TOOL_VERSION or families != {"sans-serif": "Noto Sans", "monospace": "Noto Sans Mono"}:
        print(json.dumps({"state": "unavailable", "reason": f"pinned capture runtime differs: {first_line}; {families}"}, sort_keys=True))
        return 3
    print(json.dumps({"state": "runtime-present-not-a-render-quality-pass", "version": first_line, "font_families": families}, sort_keys=True))
    return 0


def trace_review_locator():
    trace_path = HERE.parent / "reference-transfer.trace.json"
    trace = json.loads(trace_path.read_text(encoding="utf-8"))
    if not any(item.get("critique_id") == "critique-notice-raster" and item.get("status") == "inspected" for item in trace.get("render_critiques", [])):
        raise AssertionError("the raster manifest requires an actual inspected critique-notice-raster record")
    return "reference-transfer.trace.json#critique-notice-raster; actual direct inspection record in that package trace, not an automatic aesthetic judgment"


def capture(output_root, compare_expected=True):
    executable = shutil.which("rsvg-convert")
    visual_review = trace_review_locator()
    output_root.mkdir(parents=True, exist_ok=True)
    records = []
    for filename, (variant, width, height) in CAPTURES.items():
        output = output_root / filename
        source = output_root / f"{variant}.svg"
        generated = subprocess.run(
            [sys_executable(), "-B", str(HERE / "core.py"), "--variant", variant, "--output", str(source)],
            capture_output=True, text=True, timeout=15, check=False,
        )
        if generated.returncode:
            raise AssertionError(f"could not generate {variant}: {generated.stderr}")
        completed = subprocess.run(
            [executable, "-w", str(width), "-h", str(height), str(source), "-o", str(output)],
            capture_output=True, text=True, timeout=30, check=False,
        )
        if completed.returncode or not output.is_file() or output.stat().st_size == 0:
            raise AssertionError(f"Rsvg failed for {variant}: {completed.stderr.strip()}")
        data = output.read_bytes()
        if data[:8] != b"\x89PNG\r\n\x1a\n":
            raise AssertionError("optional output is not a PNG")
        actual_size = list(struct.unpack(">II", data[16:24]))
        if actual_size != [width, height]:
            raise AssertionError(f"unexpected capture dimensions: {actual_size}")
        actual_hash = hashlib.sha256(data).hexdigest()
        expected = EXPECTED / filename
        if compare_expected and actual_hash != sha256(expected):
            raise AssertionError(f"capture hash differs for {expected.name}: {actual_hash} != {sha256(expected)}")
        records.append({"path": filename, "variant": variant, "pixel_size": actual_size, "sha256": actual_hash, "comparison": "sha256"})
    report = {
        "schema_version": 1,
        "check_id": "notice-raster-capture",
        "state": "pass",
        "runtime": {"renderer": TOOL_VERSION, "resolved_font_families": {"sans-serif": "Noto Sans", "monospace": "Noto Sans Mono"}},
        "captures": records,
        "scope": "Original SVG captures at 960 by 1360 and 240 by 340 pixels, compared to original packaged capture hashes. No physical print, PDF, screen-reader, human-performance, independent-QA or universal visual-quality claim.",
        "visual_review": visual_review,
    }
    serialized = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if compare_expected and serialized != (EXPECTED / "raster-run.json").read_text(encoding="utf-8"):
        raise AssertionError("capture manifest differs from original packaged raster-run.json")
    (output_root / "raster-run.json").write_text(serialized, encoding="utf-8")
    return report


def sys_executable():
    return sys.executable


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--probe", action="store_true")
    parser.add_argument("--output-root", type=Path)
    parser.add_argument("--new-capture", action="store_true", help="Create new original captures without comparing to packaged bytes")
    args = parser.parse_args()
    if args.probe:
        raise SystemExit(probe())
    if not args.output_root:
        parser.error("--output-root is required unless --probe is used")
    report = capture(args.output_root, compare_expected=not args.new_capture)
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
