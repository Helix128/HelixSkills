#!/usr/bin/env python3
"""Optional real-font/raster observation for the original static proof."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
SVG_NS = "http" + "://" + "www.w3.org/2000/svg"
SCENES = {
    "instruction-led.svg": "raster-instruction-full.png",
    "seal-led.svg": "raster-seal-full.png",
    "instruction-long.svg": "raster-instruction-long-full.png",
    "seal-long.svg": "raster-seal-long-full.png",
    "decor-a.svg": "raster-decor-a.png",
    "decor-b.svg": "raster-decor-b.png",
}


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def probe(emit=True):
    try:
        import PIL
        import fontTools
    except (ImportError, OSError) as exc:
        if emit:
            print(json.dumps({"state": "unavailable", "reason": f"real font metrics libraries unavailable: {type(exc).__name__}: {exc}"}, sort_keys=True))
        return 3, None
    tools = {name: shutil.which(name) for name in ("rsvg-convert", "magick", "fc-match")}
    if not all(tools.values()):
        if emit:
            print(json.dumps({"state": "unavailable", "reason": f"missing raster tools: {[name for name, path in tools.items() if not path]}"}, sort_keys=True))
        return 3, None
    runtime = {"pillow": PIL.__version__, "fonttools": fontTools.__version__, "tools": tools}
    if emit:
        print(json.dumps({"state": "runtime-present-not-a-render-pass", **runtime}, sort_keys=True))
    return 0, runtime


def command(argv):
    return subprocess.run(argv, capture_output=True, text=True, timeout=30, check=False)


def require(completed, label):
    if completed.returncode:
        raise AssertionError(f"{label}: exit {completed.returncode}: {completed.stderr.strip()}")


def renderer_version(tool):
    completed = command([tool, "--version"])
    require(completed, "rasterizer version")
    return completed.stdout.strip()


def font_path(tool, source, weight):
    family = "DejaVu Sans Mono" if source == "mono" else "DejaVu Sans"
    completed = command([tool, "-f", "%{file}", f"{family}:style={'Bold' if weight == '700' else 'Book'}"])
    require(completed, f"font match {family}/{weight}")
    return Path(completed.stdout.strip())


def record_for_block(node, font_paths, fonts):
    from PIL import ImageFont
    role = node.get("data-semantic-role")
    source = node.get("data-font-source")
    weight = node.get("font-weight")
    key = (source, weight)
    if key not in font_paths:
        font_paths[key] = font_path(shutil.which("fc-match"), source, weight)
    size = int(float(node.get("font-size")))
    font_key = (*key, size)
    if font_key not in fonts:
        fonts[font_key] = ImageFont.truetype(str(font_paths[key]), size=size)
    font = fonts[font_key]
    x = float(node.get("x"))
    y = float(node.get("y"))
    leading = int(round(size * 1.32))
    tspans = node.findall(f"{{{SVG_NS}}}tspan")
    if len(tspans) > 1:
        previous = None
        for tspan in tspans:
            if tspan.get("dy") is not None and tspan.get("dy") != "0":
                leading = int(float(tspan.get("dy")))
                break
            previous = tspan
    records = []
    for index, tspan in enumerate(tspans):
        text = "".join(tspan.itertext())
        advance = float(font.getlength(text))
        ink = font.getbbox(text, anchor="ls")
        anchor = node.get("text-anchor")
        offset = 0.0 if anchor == "start" else -advance if anchor == "end" else -advance / 2
        baseline = y + index * leading
        bounds = [x + offset + ink[0], baseline + ink[1], x + offset + ink[2], baseline + ink[3]]
        records.append({
            "role": role, "line_index": index + 1, "text": text,
            "font_file": str(font_paths[key]), "font_sha256": sha256(font_paths[key]),
            "font_size_px": size, "font_weight": weight, "advance_px": round(advance, 3),
            "declared_max_advance_px": float(node.get("data-max-width")),
            "actual_ink_bbox_px": [round(value, 3) for value in bounds],
            "baseline_y_px": baseline,
            "actual_line_measure_px": round(advance, 3),
        })
    return records


def font_metrics(svg_path):
    from fontTools.ttLib import TTFont
    root = ET.parse(svg_path).getroot()
    font_paths, fonts, records = {}, {}, []
    for node in root.findall(f".//{{{SVG_NS}}}text[@data-semantic-role]"):
        records.extend(record_for_block(node, font_paths, fonts))
    for record in records:
        bounds = record["actual_ink_bbox_px"]
        if not (72 <= bounds[0] and 72 <= bounds[1] and bounds[2] <= 1656 and bounds[3] <= 1164):
            raise AssertionError(f"actual font ink leaves safe area: {record}")
        if record["advance_px"] > record["declared_max_advance_px"] + 1:
            raise AssertionError(f"actual font advance exceeded declared measure: {record}")
    collisions = []
    for index, first in enumerate(records):
        for second in records[index + 1:]:
            a, b = first["actual_ink_bbox_px"], second["actual_ink_bbox_px"]
            if max(a[0], b[0]) < min(a[2], b[2]) and max(a[1], b[1]) < min(a[3], b[3]):
                collisions.append(f"{first['role']}:{first['line_index']} vs {second['role']}:{second['line_index']}")
    if collisions:
        raise AssertionError(f"actual-font collisions in {svg_path.name}: {collisions}")
    status = [record for record in records if record["role"] == "status"]
    if root.get("data-variant") == "seal-led":
        for record in status:
            bounds = record["actual_ink_bbox_px"]
            if bounds[0] < 127 or bounds[2] > 433 or bounds[1] < 173 or bounds[3] > 467:
                raise AssertionError(f"actual seal lettering crosses its protected inner ring: {record}")
    avatar = root.find(f".//{{{SVG_NS}}}rect[@id='avatar-unit']")
    avatar_metrics = None
    for record in records:
        if record["role"] != "avatar":
            continue
        b = record["actual_ink_bbox_px"]
        x, y, w, h = [float(avatar.get(key)) for key in ("x", "y", "width", "height")]
        if not (x + 7 <= b[0] and x + w - 7 >= b[2] and y + 7 <= b[1] and y + h - 7 >= b[3]):
            raise AssertionError(f"actual avatar glyph ink does not fit its 72 px unit: {record}")
        font_revision = TTFont(str(record["font_file"]))["name"].getDebugName(5)
        avatar_metrics = {
            "unit_px": [int(w), int(h)], "unit_origin_px": [int(x), int(y)], "ink_bbox_px": b,
            "padding_guard_px": 7, "actual_font_revision": font_revision,
            "font_file": record["font_file"], "font_sha256": record["font_sha256"],
            "font_size_px": record["font_size_px"], "advance_px": record["advance_px"],
            "proof_scope": "Pillow/FreeType actual host glyph bbox/advance plus protected unit bounds; direct PNG inspection remains separate",
        }
    if avatar_metrics is None:
        raise AssertionError("avatar actual-font proof is missing")
    return {
        "source_svg": svg_path.name,
        "source_svg_sha256": sha256(svg_path),
        "text_line_count": len(records),
        "actual_collision_state": "pass: no actual-glyph bounding-box intersections",
        "all_actual_ink_within_safe_area": True,
        "lines": records,
        "avatar": avatar_metrics,
        "distinction": "Actual host font measurements and rendered output checks, not the deterministic estimates in rationale.json",
    }


def run(output_root):
    from PIL import Image, ImageChops
    import PIL
    import fontTools
    output_root.mkdir(parents=True, exist_ok=True)
    rsvg = shutil.which("rsvg-convert")
    magick = shutil.which("magick")
    renderer = renderer_version(rsvg)
    images = {}
    metrics = []
    for source, output in SCENES.items():
        source_path = HERE / source
        target = output_root / output
        require(command([rsvg, "-w", "1728", "-h", "1236", str(source_path), "-o", str(target)]), f"render {source}")
        if target.stat().st_size == 0:
            raise AssertionError(f"empty raster: {source}")
        with Image.open(target) as image:
            image.load()
            if image.size != (1728, 1236):
                raise AssertionError(f"wrong native raster size for {source}: {image.size}")
        images[output] = target
        metrics.append(font_metrics(source_path))
    crops = [
        ("raster-instruction-full.png", "raster-instruction-delivery.png", "1680x1188+24+24", "native-pixel trim delivery; no resampling"),
        ("raster-instruction-long-full.png", "raster-instruction-long-delivery.png", "1680x1188+24+24", "longest-copy native-pixel trim delivery; no resampling"),
        ("raster-instruction-long-full.png", "raster-instruction-long-detail.png", "1450x735+60+285", "native-pixel complete action/condition/three-step body detail; excludes other roles at crop boundaries; not a new fixture or delivery alternative"),
        ("raster-instruction-full.png", "raster-avatar-unit.png", "240x180+1450+980", "native-pixel avatar/contact review crop"),
    ]
    for source, output, geometry, scope in crops:
        target = output_root / output
        require(command([magick, str(images[source]), "-crop", geometry, "+repage", str(target)]), f"crop {output}")
        with Image.open(target) as image:
            image.load()
            if image.width < 200 or image.height < 100:
                raise AssertionError(f"unexpected crop dimensions for {output}: {image.size}")
        images[output] = target
    with Image.open(images["raster-decor-a.png"]) as first, Image.open(images["raster-decor-b.png"]) as second:
        first.load(); second.load()
        diff = ImageChops.difference(first.convert("RGB"), second.convert("RGB"))
        changed = sum(1 for pixel in diff.getdata() if pixel != (0, 0, 0))
    if changed < 50:
        raise AssertionError(f"decorative entropy is not visibly rasterized: only {changed} changed pixels")
    with Image.open(images["raster-instruction-full.png"]) as first, Image.open(images["raster-seal-full.png"]) as second:
        first.load(); second.load()
        structural_diff = ImageChops.difference(first.convert("RGB"), second.convert("RGB"))
        structural_changed = sum(1 for pixel in structural_diff.getdata() if pixel != (0, 0, 0))
    if structural_changed <= changed * 20:
        raise AssertionError("same-content structural change is not sufficiently distinct from decorative entropy")
    captures = []
    for name, path in sorted(images.items()):
        with Image.open(path) as image:
            size = list(image.size)
            mode = image.mode
        captures.append({"path": name, "pixel_size": size, "mode": mode, "sha256": sha256(path), "review_scale": "1.0 / native pixels; no resized proxy"})
    report = {
        "schema_version": 1,
        "check_id": "static-real-font-raster",
        "state": "pass",
        "scope": "CPU rsvg-rendered PNGs plus actual host font metrics and exact pixel crops. This is not physical print, PDF, VR, independent visual QA or a universal legibility result.",
        "runtime": {
            "rsvg_convert": renderer,
            "pillow": PIL.__version__,
            "fonttools": fontTools.__version__,
            "image_magick": command([magick, "-version"]).stdout.splitlines()[0],
            "font_tools": "fc-match / locally installed DejaVu fonts; no downloaded or bundled font file",
        },
        "captures": captures,
        "font_observations": metrics,
        "decorative_entropy": {
            "changed_pixels": changed,
            "total_pixels": 1728 * 1236,
            "changed_fraction": round(changed / (1728 * 1236), 8),
            "semantic_content_preserved_by_required_core": True,
            "scope": "Visible bleed-only decoration difference; not a structural iteration and absent from delivery crops",
        },
        "structural_pixel_difference": {
            "instruction_vs_seal_changed_pixels": structural_changed,
            "ratio_to_decorative_changed_pixels": round(structural_changed / changed, 4),
        },
        "direct_image_review_status": "pending separate view_image inspection; script success is not a visual-quality claim",
    }
    (output_root / "raster-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--probe", action="store_true")
    parser.add_argument("--output-root", type=Path)
    args = parser.parse_args(argv)
    status, _runtime = probe(emit=args.probe)
    if args.probe:
        raise SystemExit(status)
    if status:
        raise SystemExit(status)
    if not args.output_root:
        parser.error("--output-root is required for real raster execution")
    report = run(args.output_root)
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
