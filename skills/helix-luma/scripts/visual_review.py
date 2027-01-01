#!/usr/bin/env python3
"""Build deterministic, inspectable contact sheets for integrated Luma fixtures.

This program validates and renders fixture evidence; it never performs or records
visual acceptance.  It only writes inside a new, empty output directory.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import sys

import PIL
from PIL import Image, ImageDraw, ImageFont, ImageOps

# A copied skill remains independently executable.  No checkout path is trusted.
import effects as _effects
import luma
from flagship import common, registry as _registry

VERSION = "1.0.1"
SCHEMA_VERSION = 1
FAMILIES = tuple(_registry.FAMILY_MODULES)
REQUIRED_OPERATIONS = {name for names in _registry.FAMILY_MODULES.values() for name in names}
DEFAULT_FIXTURES = Path(__file__).resolve().parents[1] / "examples" / "flagship"
HEX64 = re.compile(r"^[0-9a-f]{64}$")
SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
ALLOWED_ORIGINS = {"original-procedural"}
ALLOWED_LICENSES = {"CC0-1.0"}
HEIGHT = 22
BACKGROUND = (13, 17, 23)
PANEL = (22, 28, 36)
FOREGROUND = (236, 240, 245)
MUTED = (177, 190, 204)
ACCENT = (104, 203, 218)


class ReviewError(ValueError):
    """Invalid command or an unsafe input/output path."""


class Reporter:
    """Keep failed and unavailable evidence distinct from successful checks."""

    def __init__(self):
        self.checks = []
        self.assets = []
        self.failures = []
        self.unavailable = []

    def check(self, name, passed, detail, required=True):
        item = {"name": name, "status": "pass" if passed else ("fail" if required else "unavailable"),
                "required": bool(required), "detail": str(detail)}
        self.checks.append(item)
        if not passed:
            target = self.failures if required else self.unavailable
            target.append(f"{name}: {detail}")
        return passed

    def fail(self, name, detail):
        return self.check(name, False, detail)

    def optional(self, name, passed, detail):
        return self.check(name, passed, detail, required=False)

    def asset(self, family, case, role, name, info=None):
        item = {"family": family, "case": case, "role": role, "path": name,
                "path_base": "generated" if role.startswith("native-") or role == "fresh-primary-render" else "fixture"}
        if info:
            item.update({key: info[key] for key in
                         ("exists", "sha256", "width", "height", "oriented_width", "oriented_height",
                          "mode", "format", "png_color_type", "bit_depth", "alpha", "icc", "exif_orientation")
                         if key in info})
        self.assets.append(item)
        return item

    def counts(self):
        return {status: sum(item["status"] == status for item in self.checks)
                for status in ("pass", "fail", "unavailable")}


def _json_bytes(value):
    return (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")


def _sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def _file_sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _relative(path, root):
    return path.resolve().relative_to(root.resolve()).as_posix()


def _safe_name(value, field="path"):
    if not isinstance(value, str) or not value or "\x00" in value or "\\" in value:
        raise ReviewError(f"{field} must be a nonempty relative POSIX path")
    path = PurePosixPath(value)
    if path.is_absolute() or not path.parts or any(part in ("", ".", "..") for part in path.parts):
        raise ReviewError(f"unsafe {field}: {value!r}")
    return path


def _resource(family_root, fixture_root, value, field="path", allow_generator=False):
    if allow_generator:
        # The verified generator form is deliberately ../generate.py, rather than
        # pretending every family uses the same entry path.
        if not isinstance(value, str):
            raise ReviewError(f"unsafe {field}")
        base = PurePosixPath(value)
        if not (value == "generate.py" or
                (len(base.parts) == 2 and base.parts[0] == ".." and base.parts[1] == "generate.py")):
            raise ReviewError(f"unsafe generator entry: {value!r}")
        # Only the reviewed family generator, never an unbound clone inside a fixture.
        candidate = fixture_root.parent / "generate.py"
    else:
        candidate = fixture_root.joinpath(*_safe_name(value, field).parts)
    resolved = candidate.resolve()
    if not resolved.is_relative_to(family_root.resolve()):
        raise ReviewError(f"{field} escapes its family root")
    return resolved


def _load_json(path):
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError, OverflowError) as exc:
        raise ReviewError(f"invalid JSON: {path.name}: {exc}") from exc
    if not isinstance(payload, dict):
        raise ReviewError(f"JSON root must be an object: {path.name}")
    return payload


def _image_info(path):
    """Decode the complete image, retaining raw and EXIF-oriented metadata."""
    if not path.is_file():
        return {"exists": False, "error": "file does not exist"}
    try:
        with Image.open(path) as source:
            info = {
                "exists": True,
                "format": source.format,
                "mode": source.mode,
                "width": source.width,
                "height": source.height,
                "icc": bool(source.info.get("icc_profile")),
                "exif_orientation": source.getexif().get(274, 1),
                "alpha": "A" in source.getbands() or "transparency" in source.info,
            }
            if source.format == "PNG":
                # GL-limited reads are avoided: only the bounded PNG IHDR is inspected.
                with path.open("rb") as stream:
                    header = stream.read(33)
                if len(header) != 33 or header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR":
                    raise ValueError("invalid PNG signature/IHDR")
                info.update(bit_depth=header[24], png_color_type=header[25])
            else:
                info["bit_depth"] = 8
            oriented = ImageOps.exif_transpose(source)
            info.update(oriented_width=oriented.width, oriented_height=oriented.height)
            source.load()  # Corrupted references are failures, not missing evidence.
            info["sha256"] = _file_sha(path)
            return info
    except (OSError, SyntaxError, ValueError, TypeError) as exc:
        return {"exists": True, "error": f"undecodable image: {type(exc).__name__}: {exc}", "sha256": _file_sha(path)}


def _load_display(path, data_png=False):
    """Return an sRGB display copy, leaving the source bytes and EXIF untouched."""
    if data_png:
        with Image.open(path) as source:
            image = ImageOps.exif_transpose(source).convert("RGBA")
    else:
        image = luma.png_image(luma.load(path)).convert("RGBA")
    backing = Image.new("RGBA", image.size, (29, 32, 38, 255))
    draw = ImageDraw.Draw(backing)
    step = max(4, min(image.size) // 12)
    for y in range(0, image.height, step):
        for x in range(0, image.width, step):
            if (x // step + y // step) % 2:
                draw.rectangle((x, y, min(image.width - 1, x + step - 1),
                                min(image.height - 1, y + step - 1)), fill=(55, 60, 68, 255))
    return Image.alpha_composite(backing, image).convert("RGB")


def _font(size=14, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    try:
        return ImageFont.truetype(name, size)
    except OSError:
        # Pillow's bundled engine is deterministic; never search user font folders.
        return ImageFont.load_default(size=size)


def _wrap(draw, text, font, width):
    lines = []
    for paragraph in str(text).splitlines() or [""]:
        words = paragraph.split()
        if not words:
            lines.append("")
        line = ""
        for word in words:
            candidate = word if not line else line + " " + word
            if draw.textlength(candidate, font=font) <= width:
                line = candidate
                continue
            if line:
                lines.append(line)
            # Long identifiers/hashes are split by measured codepoints; characters
            # are never replaced with control glyphs or silently wrapped away.
            while draw.textlength(word, font=font) > width and len(word) > 1:
                low, high = 1, len(word) - 1
                while low < high:
                    middle = (low + high + 1) // 2
                    if draw.textlength(word[:middle], font=font) <= width:
                        low = middle
                    else:
                        high = middle - 1
                lines.append(word[:low])
                word = word[low:]
            line = word
        if line:
            lines.append(line)
    return lines or [""]


def _text(draw, xy, text, width, font=None, fill=FOREGROUND, max_lines=None):
    font = font or _font()
    lines = _wrap(draw, text, font, width)
    if max_lines and len(lines) > max_lines:
        lines = lines[:max_lines]
        last = lines[-1]
        while last and draw.textlength(last + "...", font=font) > width:
            last = last[:-1]
        lines[-1] = last + "..."
    for index, line in enumerate(lines):
        draw.text((xy[0], xy[1] + index * HEIGHT), line, font=font, fill=fill)
    return len(lines) * HEIGHT


CROP_MARGIN_X = 16
CROP_MAX_ZOOM = 8
CROP_MAX_BODY_WIDTH = 2400
CROP_MAX_BODY_HEIGHT = 1200
FOOTER_BOTTOM_PADDING = 4


def _load_stage_rgba(path):
    """Load alpha-preserving sRGB RGBA without changing file bytes or skipping EXIF/ICC."""
    try:
        return luma.png_image(luma.load(path)).convert("RGBA"), _file_sha(path)
    except (OSError, SyntaxError, ValueError, TypeError) as exc:
        raise ReviewError(f"cannot read native crop stage {path.name}: {exc}") from exc


def _validate_crop_box(box, size, filename, role):
    if not isinstance(size, (tuple, list)) or len(size) != 2:
        raise ReviewError(f"invalid {role} stage dimensions for {filename}")
    width, height = size
    if (not isinstance(box, (list, tuple)) or len(box) != 4 or
            any(isinstance(value, bool) or not isinstance(value, int) for value in box)):
        raise ReviewError(f"{filename}: native crop box must be four integer [left,top,right,bottom] coordinates")
    left, top, right, bottom = box
    if left < 0 or top < 0 or right <= left or bottom <= top:
        raise ReviewError(f"{filename}: native crop has negative/empty extent {box}")
    if right > width or bottom > height:
        raise ReviewError(f"{filename}: native crop {box} exceeds oriented {role} stage {width}x{height}")
    return tuple(box)


def _review_crop_scale(width, height):
    """Choose integer zoom from geometry, not from a clipping viewport."""
    if width <= 0 or height <= 0:
        raise ReviewError("native crop region must have positive dimensions")
    return min(CROP_MAX_ZOOM, max(1, min(CROP_MAX_BODY_WIDTH // width,
                                        CROP_MAX_BODY_HEIGHT // height)))


def _wrapped_text_bounds(draw, xy, text, width, font):
    """Measure the actual wrapped draw calls, retaining every line and descender.

    Pillow's default ``la`` anchor is used both here and by ``draw.text``.
    The caller must provide enough canvas around these measured ink bounds.
    """
    if not isinstance(text, str) or isinstance(width, bool) or not isinstance(width, int) or width < 1:
        raise ReviewError("text layout requires string content and positive canvas width")
    lines = _wrap(draw, text, font, width)
    boxes = [draw.textbbox((xy[0], xy[1] + index * HEIGHT), line, font=font)
             for index, line in enumerate(lines)]
    ink = [min(box[0] for box in boxes), min(box[1] for box in boxes),
           max(box[2] for box in boxes), max(box[3] for box in boxes)] if boxes and any(text.strip()) else None
    return {"lines": lines, "line_boxes": boxes, "ink_bounds": ink,
            "reserved_bottom": (ink[3] + FOOTER_BOTTOM_PADDING) if ink else xy[1]}


def _make_review_crop(base_path, box, case, base_role, stored_reference):
    """Return a complete scaled RGBA region, exact layout and explicit provenance.

    Every source pixel maps to a scale-by-scale rectangle in the returned canvas;
    no viewport or integer coordinate clamp is allowed to discard part of ``box``.
    """
    stage, stage_sha = _load_stage_rgba(base_path)
    box = _validate_crop_box(box, stage.size, stored_reference, base_role)
    width, height = box[2] - box[0], box[3] - box[1]
    scale = _review_crop_scale(width, height)
    crop = stage.crop(box)
    body = crop.resize((width * scale, height * scale), Image.Resampling.NEAREST)
    canvas_width = body.width + 2 * CROP_MARGIN_X
    caption = (f"{case} | {base_role} | source {base_path.name} | declared native box {box} | zoom x{scale}; "
               f"RGBA; complete declared extent; delivery-native sampling not guaranteed; exact body placement is recorded in the review manifest")
    caption_width = canvas_width - 16
    temporary_draw = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    caption_lines = _wrap(temporary_draw, caption, _font(11), caption_width)
    body_y = max(52, 12 + HEIGHT * len(caption_lines))
    footer = "Stored reference is separate evidence; current/previous stage pixels above are freshly loaded and complete."
    footer_origin = (8, body_y + body.height + 4)
    footer_layout = _wrapped_text_bounds(temporary_draw, footer_origin, footer, caption_width, _font(10))
    footer_bounds = footer_layout["ink_bounds"]
    footer_height = max(0, footer_bounds[3] - (body_y + body.height)) + FOOTER_BOTTOM_PADDING if footer_bounds else FOOTER_BOTTOM_PADDING
    body_x = CROP_MARGIN_X
    canvas_height = body_y + body.height + footer_height
    labeled = Image.new("RGBA", (canvas_width, canvas_height), (*BACKGROUND, 255))
    # Preserve stage RGBA exactly: transparency is not flattened onto the checker.
    labeled.paste(body, (body_x, body_y))
    draw = ImageDraw.Draw(labeled)
    _text(draw, (8, 3), caption, caption_width, _font(11))
    _text(draw, footer_origin, footer, caption_width, _font(10), MUTED)
    measured_footer = _wrapped_text_bounds(draw, footer_origin, footer, caption_width, _font(10))
    if (measured_footer != footer_layout or footer_bounds[0] < 0 or footer_bounds[1] < body_y + body.height
            or footer_bounds[2] > canvas_width or footer_bounds[3] + FOOTER_BOTTOM_PADDING > canvas_height):
        raise ReviewError(f"crop footer layout escapes its measured canvas: {measured_footer['line_boxes']}")
    metadata = {
        "crop_box": list(box), "source_stage": base_role, "source_path": base_path.name,
        "source_sha256": stage_sha, "stored_reference": stored_reference,
        "coordinate_space": "oriented native stage pixels [left,top,right,bottom]",
        "zoom_integer": scale, "sampling": "nearest-neighbor",
        "canvas_size": list(labeled.size), "body_size": list(body.size),
        "body_position": [body_x, body_y], "header_height": body_y, "footer_height": footer_height,
        "footer_text": footer, "footer_line_boxes": [list(bound) for bound in measured_footer["line_boxes"]],
        "footer_ink_bounds": footer_bounds, "footer_bottom_padding": FOOTER_BOTTOM_PADDING,
        "body_padding": [CROP_MARGIN_X, body_y, CROP_MARGIN_X, footer_height],
        "body_range": {"x": [body_x, body_x + body.width], "y": [body_y, body_y + body.height]},
        "visible_source_span": [width, height], "visible_source_pixel_count": width * height,
        "mode": "RGBA", "region_complete": True, "lost_columns": 0,
        "color_provenance": "existing luma.load ICC/EXIF then luma.png_image; no effect-stage substitution",
        "alpha_preservation": "stage RGBA retained; no checker compositing within body",
        "delivery_native_guaranteed": False,
    }
    return labeled, metadata


def _caption_params(recipe):
    """Flatten editable params, keeping effect identity and hex color cells explicit."""
    result = []
    try:
        for layer_index, layer in enumerate(recipe.get("layers", [])):
            for op_index, operation in enumerate(layer.get("operations", [])):
                values = {key: value for key, value in operation.items() if key not in ("op", "version", "mask")}
                encoded = json.dumps(values, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
                result.append(f"L{layer_index + 1}.{op_index + 1} {operation.get('op', '?')} {encoded}")
    except (AttributeError, TypeError, ValueError):
        return ["Recipe parameters unavailable; see validation failures."]
    return result or ["No operations; unmodified source/preview."]


def _artifact_link(path, outdir):
    relative = _relative(path, outdir)
    return {"path": relative, "relative_path": relative, "sha256": _file_sha(path),
            "bytes": path.stat().st_size}


def _write_new(path, data):
    """Atomic, fail-closed single-item writes; never truncate existing evidence."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() or path.is_symlink():
        raise ReviewError(f"refusing to overwrite output: {path}")
    temporary = path.with_name(f".{path.name}.new-{os.getpid()}")
    if temporary.exists():
        raise ReviewError(f"refusing to overwrite temporary output: {temporary}")
    try:
        with temporary.open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
    return path


def _new_output_root(value, fixtures_root=None):
    if value is None:
        raise ReviewError("--outdir is required")
    # abspath normalizes dot components without hiding existing symlink parents
    # behind resolve(), which would make is_symlink() useless on the candidate.
    root = Path(os.path.abspath(os.path.expanduser(value)))
    if root == Path(root.anchor):
        raise ReviewError("filesystem root cannot be an output directory")
    for candidate in (root, *root.parents):
        if candidate.is_symlink():
            raise ReviewError(f"outdir and its existing parents must not be symlinks: {candidate}")
    if fixtures_root is not None:
        inventory = Path(fixtures_root).resolve()
        if root == inventory or root.is_relative_to(inventory):
            raise ReviewError(f"outdir must be outside read-only fixture inventory: {root}")
    if root.exists():
        if root.is_symlink() or not root.is_dir():
            raise ReviewError("outdir must be a real directory")
        if any(root.iterdir()):
            raise ReviewError(f"refusing nonempty output directory: {root}")
    else:
        root.mkdir(parents=True, exist_ok=False)
    return root


def _discover(fixtures_root, families, cases):
    wanted = set(cases)
    paths = []
    by_id = {}
    for family in families:
        directory = fixtures_root / family
        if not directory.is_dir():
            raise ReviewError(f"missing integrated family: {family}")
        manifests = sorted(directory.glob("*/manifest.json"))
        if not cases and len(manifests) < 3:
            raise ReviewError(f"{family}: requires at least three real cases, found {len(manifests)}")
        for path in manifests:
            identifier = _load_json(path).get("id")
            if identifier in by_id:
                raise ReviewError(f"duplicate selected case ID: {identifier}")
            by_id[identifier] = path
            if not cases or identifier in wanted:
                paths.append(path)
    unknown = wanted - set(by_id)
    if unknown:
        raise ReviewError(f"requested case not in selected families: {sorted(unknown)[0]}")
    if not paths:
        raise ReviewError("no fixtures selected")
    return paths


def _reference_hash(reporter, family, case, role, path, expected, inventory_name=None, required=False):
    label = inventory_name or path.name
    info = _image_info(path) if path.suffix.lower() in (".png", ".jpg", ".jpeg") else None
    file_exists = path.is_file()
    reporter.check(f"{role}.exists", file_exists, label)
    if not file_exists:
        reporter.asset(family, case, role, label, info)
        return False
    actual = _file_sha(path)
    if expected is not None:
        reporter.check(f"{role}.sha256", isinstance(expected, str) and HEX64.fullmatch(expected) and actual == expected,
                       f"{label}: expected {expected!r}, actual {actual}")
    elif required:
        reporter.fail(f"{role}.sha256", f"missing required SHA-256: {label}")
    if info is not None:
        reporter.check(f"{role}.decodes", not info.get("error"), f"{label}: {info.get('error', 'complete raster decode')}")
    reporter.asset(family, case, role, label, info or {"exists": True, "sha256": actual})
    return not (info or {}).get("error", False)


def _audit_provenance(manifest, path, reporter):
    family, case = path.parent.parent.name, path.parent.name
    for field in ("schema_version", "id", "family", "title", "origin", "license_permission", "attribution",
                  "generator", "seed", "input", "previous", "recipe", "output", "expected", "evidence", "review"):
        reporter.check(f"schema.{field}", field in manifest, f"{path.name}: missing {field}")
    reporter.check("schema.identity", manifest.get("schema_version") == 1 and not isinstance(manifest.get("schema_version"), bool)
                   and manifest.get("id") == case and manifest.get("family") == family and bool(SAFE_ID.fullmatch(case)),
                   f"expected schema 1, id {case}, family {family}")
    origin = manifest.get("origin")
    reporter.check("origin.kind", isinstance(origin, dict) and origin.get("kind") in ALLOWED_ORIGINS
                   and isinstance(origin.get("creator"), str) and origin["creator"].strip()
                   and isinstance(origin.get("description"), str) and origin["description"].strip(),
                   "only documented original-procedural sources with creator/description are admissible")
    license_info = manifest.get("license_permission")
    reporter.check("license.permission", isinstance(license_info, dict) and license_info.get("spdx") in ALLOWED_LICENSES
                   and isinstance(license_info.get("permission"), str) and license_info["permission"].strip()
                   and isinstance(license_info.get("evidence"), str) and license_info["evidence"].strip(),
                   "foreign/undocumented permission is excluded; no universal CC0 assumption")
    reporter.check("attribution.present", isinstance(manifest.get("attribution"), str) and manifest["attribution"].strip(),
                   "nonempty creator attribution is required even for CC0")
    if manifest.get("origin", {}).get("kind") == "original-procedural":
        generator, seed = manifest.get("generator"), manifest.get("seed")
        valid_seed = isinstance(seed, int) and not isinstance(seed, bool) and 0 <= seed <= 2**32 - 1
        reporter.check("generator.seed", valid_seed, f"seed must be uint32, observed {seed!r}")
        reporter.check("generator.schema", isinstance(generator, dict) and
                       isinstance(generator.get("entry"), str) and generator.get("variant") == case and
                       isinstance(generator.get("command"), str) and generator["command"].strip() and
                       isinstance(generator.get("algorithm_version"), int) and not isinstance(generator.get("algorithm_version"), bool),
                       "entry, exact variant, command and algorithm version are required")
        if isinstance(generator, dict) and isinstance(generator.get("entry"), str):
            try:
                entry = _resource(path.parent.parent, path.parent, generator["entry"], "generator.entry", True)
                dedication = entry.is_file() and "CC0-1.0 dedication:" in entry.read_text(encoding="utf-8")
                generator_link = Path(os.path.relpath(entry, start=path.parent)).as_posix()
                _reference_hash(reporter, family, case, "generator", entry, generator.get("sha256"), generator_link, required=True)
                _generator_anchor(manifest, path, reporter, family)
                reporter.check("license.dedication", dedication,
                               f"{generator['entry']}: matching generator lacks literal CC0-1.0 dedication")
            except (ReviewError, OSError, UnicodeError) as exc:
                reporter.fail("generator.entry", str(exc))
    reporter.check("recipe.editable", isinstance(manifest.get("recipe"), str) and manifest["recipe"].strip(),
                   "an editable versioned JSON recipe is required")


def _audit_recipe(manifest, path, reporter):
    family, case = path.parent.parent.name, path.parent.name
    result = None
    try:
        recipe_path = _resource(path.parent.parent, path.parent, manifest["recipe"], "recipe")
        _reference_hash(reporter, family, case, "recipe", recipe_path, None, manifest["recipe"])
        recipe = _load_json(recipe_path)
        expected = manifest.get("expected", {})
        reporter.check("recipe.version", recipe.get("version") == 1 and not isinstance(recipe.get("version"), bool), "recipe version 1")
        reporter.check("recipe.size", recipe.get("size") == expected.get("size"), f"recipe and expected.size differ: {recipe.get('size')}")
        reporter.check("recipe.layers", isinstance(recipe.get("layers"), list) and bool(recipe["layers"]),
                       "at least one editable layer is required")
        operations = [op for layer in recipe.get("layers", []) for op in layer.get("operations", []) if isinstance(op, dict)]
        used = {op.get("op") for op in operations if isinstance(op.get("op"), str) and op["op"].startswith("flagship.")}
        reporter.check("recipe.family_operation", any(name.startswith(f"flagship.{family}.") for name in used),
                       f"no editable operation belongs to {family}: {sorted(used)}")
        result = recipe
    except (ReviewError, KeyError, TypeError, AttributeError) as exc:
        reporter.fail("recipe.parse", str(exc))
    input_path = _resource(path.parent.parent, path.parent, manifest["input"], "input")
    _reference_hash(reporter, family, case, "input", input_path,
                    manifest.get("input_sha256", (manifest.get("source_sha256") or {}).get(manifest["input"])), manifest["input"], required=True)
    previous_path = _resource(path.parent.parent, path.parent, manifest["previous"], "previous")
    _reference_hash(reporter, family, case, "previous", previous_path, manifest.get("previous_sha256"), manifest["previous"])
    output_path = _resource(path.parent.parent, path.parent, manifest["output"], "output")
    expected_output = manifest.get("expected", {})
    _reference_hash(reporter, family, case, "output", output_path, expected_output.get("sha256"), manifest["output"], required=True)
    output_info = _image_info(output_path)
    size = output_info.get("oriented_width"), output_info.get("oriented_height")
    reporter.check("output.dimensions", list(size) == expected_output.get("size"),
                   f"{manifest['output']}: actual {list(size)} expected {expected_output.get('size')}")
    reporter.check("output.raster_contract", output_info.get("format") == "PNG" and output_info.get("mode") == "RGBA" and output_info.get("bit_depth") == 8 and output_info.get("png_color_type") == 6, f"{manifest['output']}: expected 8-bit PNG color-type 6 RGBA; observed format={output_info.get('format')} mode={output_info.get('mode')} bit_depth={output_info.get('bit_depth')} color_type={output_info.get('png_color_type')}")
    for name, digest in manifest.get("source_sha256", {}).items():
        try:
            source = _resource(path.parent.parent, path.parent, name, "source_sha256 key")
            _reference_hash(reporter, family, case, "source", source, digest, name, required=True)
        except ReviewError as exc:
            reporter.fail("source.path", str(exc))
    for role, record in manifest.get("protection", {}).items():
        try:
            protected = _resource(path.parent.parent, path.parent, role, "protection key")
            _reference_hash(reporter, family, case, "mask-protected-control", protected, record.get("sha256"), role, required=True)
        except (ReviewError, AttributeError) as exc:
            reporter.fail("protection.schema", str(exc))
    for role, record in manifest.get("auxiliary_inputs", {}).items():
        if not isinstance(record, dict) or "path" not in record:
            reporter.fail("auxiliary.schema", f"{role}: missing path")
            continue
        try:
            auxiliary = _resource(path.parent.parent, path.parent, record["path"], f"auxiliary.{role}")
            _reference_hash(reporter, family, case, "auxiliary", auxiliary, record.get("sha256"), record["path"], required=True)
            dimensions = record.get("dimensions")
            if dimensions:
                info = _image_info(auxiliary)
                oriented = [info.get("oriented_width"), info.get("oriented_height")]
                raw = [info.get("width"), info.get("height")]
                reporter.check(f"auxiliary.{role}.raw_dimensions", raw == dimensions.get("raw"),
                               f"{record['path']}: actual natural {raw}, documented raw {dimensions.get('raw')}")
                reporter.check(f"auxiliary.{role}.dimensions", oriented == dimensions.get("oriented"),
                               f"{record['path']}: actual {oriented}, manifest {dimensions.get('oriented')}")
                reporter.check(f"auxiliary.{role}.orientation", info.get("exif_orientation") == dimensions.get("exif_orientation"),
                               f"{record['path']}: orientation mismatch")
                reporter.check(f"auxiliary.{role}.icc", info.get("icc") == (dimensions.get("icc") not in (None, "untagged sRGB input")),
                               f"{record['path']}: actual ICC {info.get('icc')}, declaration {dimensions.get('icc')}")
        except ReviewError as exc:
            reporter.fail("auxiliary.path", str(exc))
    # Normalize explicit evidence variants. Settings, backings or evidence without
    # a raster file are still checks, never silently promoted to visual PASS.
    evidence = manifest.get("evidence", {}) if isinstance(manifest.get("evidence"), dict) else {}
    controls = []
    control_roles = ("original", "edited_output", "opaque_control_output", "edge_control_output",
                     "offset_output", "gpu_fallback_output", "phase_zero_output", "pre_output",
                     "canonical_output", "samples_8_output", "first_ink_previous", "surface_stage")
    for role in control_roles:
        if isinstance(evidence.get(role), str):
            controls.append((role, evidence[role], None, None))
    for role in ("backings", "light_dark_backings"):
        for index, (filename, digest, record) in enumerate(_raster_value_list(
                evidence.get(role), f"evidence.{role}")):
            controls.append((f"{role}[{index}]", filename, digest, record))
    converted = list(controls)
    for role, value in list(evidence.items()):
        if (role.endswith("_output") and isinstance(value, str)
                and not any(name == role and filename == value for name, filename, _, _ in converted)):
            converted.append((role, value, None, None))
    for role in ("mask_overlay", "delivery", "delivery_preview", "delivery_size", "previous_delivery"):
        if role in evidence and evidence[role] is None:
            reporter.optional(f"evidence.{role}.available", False, "explicitly null optional raster evidence is not available")
        elif evidence.get(role) is not None:
            converted.append((role, evidence[role], None, None))
    for role, filename, digest, record in converted:
        try:
            target = _resource(path.parent.parent, path.parent, filename, f"evidence.{role}")
            _reference_hash(reporter, family, case, role, target, digest, filename,
                            required=digest is not None)
            if isinstance(record, dict) and "dimensions" in record:
                info = _image_info(target)
                source_size = [info.get("oriented_width"), info.get("oriented_height")]
                reporter.check(f"{role}.dimensions", source_size == record["dimensions"],
                               f"{filename}: actual {source_size}, documented {record['dimensions']}")
        except ReviewError as exc:
            reporter.fail(f"evidence.{role}", str(exc))
    reporter.check("expected.numeric", isinstance(manifest.get("expected", {}).get("numeric"), list) and bool(manifest["expected"]["numeric"]),
                   "numeric assertion IDs retained (executed by family tests plus fresh primary CPU render)")
    reporter.check("expected.visual_evidence", isinstance(manifest.get("expected", {}).get("visual_evidence"), list)
                   and bool(manifest["expected"]["visual_evidence"]), "observable review criteria present; generator does not judge them")
    return result


def _runtime_contracts(reporter):
    records = _registry.records()
    used = {record["id"]: record for record in records.values() if record["id"] in REQUIRED_OPERATIONS}
    reporter.check("_registry.complete", set(used) == REQUIRED_OPERATIONS and len(records) == len(REQUIRED_OPERATIONS),
                   f"discovered {len(records)}/{len(REQUIRED_OPERATIONS)} frozen operations")
    for name, record in sorted(used.items()):
        mode = record["alpha_behavior"]
        reference_op = {"op": name, "radius": 0} if name.endswith("lens") else {"op": name}
        if name.endswith("procedural.sdf"):
            reference_op["primitives"] = [{"type": "circle", "center": [0.5, 0.5], "radius": 0.4}]
        elif name.endswith("color.selective"):
            reference_op["selectors"] = [{"center": 120, "width": 30, "feather": 10}]
        elif name.endswith("print.duotone"):
            reference_op.update(dark_color="#102030", light_color="#f0e0c0")
        elif name.endswith("print.riso"):
            reference_op["inks"] = [{"color": "#e03020"}, {"color": "#1060a0"}]
        if name in ("flagship.bokeh.depth", "flagship.relight.surface"):
            reference_op = {"op": name, "depth": "depth.png", "focus": 0.5, "depth_scale": 0.5, "max_radius": 0} if name.endswith("depth") else {"op": name, "normals": "normal.png"}
        for operation in [reference_op]:
            ops = [{"op": "offset", "x": 0, "y": 0}, operation]
            recipe = {"version": 1, "size": [2, 1], "layers": [{"type": "image", "path": "runtime.png", "operations": ops}]}
            root = _runtime_probe_root()
            try:
                data, events = luma.render(recipe, root, "cpu")
                baseline_recipe = {"version": 1, "size": [2, 1], "layers": [
                    {"type": "image", "path": "runtime.png", "operations": [ops[0]]}]}
                baseline_data = luma.render(baseline_recipe, root, "cpu")[0]
                reported = dict(next(event for event in events if event["op"] == name))
                reported.pop("cpu_ms", None); reported.pop("total_ms", None); reported.pop("gpu_ms", None)
                shape = list(data.shape)
                identity_good = bool(common.np.array_equal(data[0, 1], baseline_data[0, 1]))
                reporter.check(f"contract.{name}.runtime", shape == [1, 2, 4] and common.np.isfinite(data).all()
                               and (identity_good or mode == "synthesize"),
                               f"shape {shape}; nonzero-mask hidden RGBA retained={identity_good}; synth={mode == 'synthesize'}")
                reporter.check(f"contract.{name}.cpu_event", reported.get("backend") == "cpu" and bool(reported.get("reason")),
                               repr(reported))
                # Protect row zero after the offset; this is a real compositor
                # mask check, not an inference from a metadata-only alpha flag.
                protected = copy.deepcopy(operation)
                protected["mask"] = {"shape": "rectangle", "bounds": [0, 0, 1, 1]}
                protected_recipe = copy.deepcopy(recipe)
                protected_recipe["layers"][0]["operations"][1] = protected
                protected_data, protected_events = luma.render(protected_recipe, root, "gpu")
                for layer in protected_recipe["layers"]:
                    layer_data = luma.load(root / layer["path"])
                    for candidate in layer.get("operations", []):
                        before = layer_data.copy()
                        if "mask" not in candidate:
                            layer_data = _effects.apply(layer_data, candidate, root)
                            continue
                        candidate_mask = luma.coverage(candidate["mask"], root,
                                                       [layer_data.shape[1], layer_data.shape[0]])
                        changed = _registry.apply(before, candidate, root)
                        layer_data = changed
                        layer_data[candidate_mask == 0] = before[candidate_mask == 0]
                        # Reproduce the existing compositor exactly, including
                        # premultiplied interpolation, dtype and hidden RGB.
                        premultiplied = luma.premultiply(changed) * candidate_mask[..., None] + luma.premultiply(before) * (1 - candidate_mask[..., None])
                        layer_data = luma.straight(premultiplied)
                        layer_data[candidate_mask == 0] = before[candidate_mask == 0]
                exact = bool(common.np.array_equal(layer_data, protected_data))
                event = next(event for event in protected_events if event["op"] == name)
                reporter.check(f"contract.{name}.protected_alpha", exact and protected_data.dtype == common.np.float32,
                               f"zero rectangle restores complete source RGBA/alpha: {exact}")
                reporter.check(f"contract.{name}.fallback", event["backend"] == "cpu" and event.get("reason") == "unsupported GPU operation or format",
                               f"request=gpu actual={event['backend']} reason={event.get('reason')}")
            except Exception as exc:
                reporter.fail(f"contract.{name}.runtime", f"runtime enforcement failed: {type(exc).__name__}: {exc}")
        if mode == "filter":
            try:
                operations = [{"op": "offset", "x": 0, "y": 0},
                              {"op": name, "radius": 2, "samples": 4} if name.endswith("lens") else
                              {"op": name, "depth": "depth.png", "focus": .5, "depth_scale": .5, "max_radius": 2, "samples": 4}]
                recipe = {"version": 1, "size": [2, 1], "layers": [{"type": "image", "path": "runtime.png", "operations": operations}]}
                before = luma.load(_runtime_probe_root() / "runtime.png")
                data, _ = luma.render(recipe, _runtime_probe_root(), "cpu")
                alpha_ok = bool((data[0, 0, 3] != before[0, 0, 3]).item())
                reporter.check(f"contract.{name}.alpha_filter", alpha_ok,
                               f"premultiplied outside sample changed alpha {before[0, 0, 3]} -> {data[0, 0, 3]}")
            except Exception as exc:
                reporter.fail(f"contract.{name}.alpha_filter", str(exc))
    reporter.check("runtime.rectangle_crop", _rectangle_crop_probe(), "Luma enforces rectangle bounds, crop order and native coordinates")
    reporter.check("runtime.exif_orientation", _orientation_probe(), "EXIF 6 raw 2x3 is observed after transposition as 3x2 with coordinate-directed RGB")
    reporter.check("runtime.depth_bounds", _data_probe("depth", "L"), "common.load_data_png enforces raw codes, untagged mode and layer dimensions")
    reporter.check("runtime.normal_range", _data_probe("normal", "RGB"), "common.load_data_png enforces raw RGB codes, coordinates and [-1,1] range")


def _runtime_probe_root():
    if not hasattr(_runtime_probe_root, "path"):
        import tempfile
        handle = tempfile.TemporaryDirectory(prefix="luma visual contract ")
        root = Path(handle.name)
        image = Image.new("RGBA", (2, 1), (20, 40, 80, 255))
        image.putpixel((0, 0), (10, 20, 30, 128))
        image.putpixel((1, 0), (123, 45, 67, 0))
        image.save(root / "runtime.png", icc_profile=luma.SRGB, exif=Image.Exif())
        # Runtime uses linear conversion, so hidden RGB is the exactly encoded code ratio.
        source = Image.new("RGB", (3, 2))
        for y in range(2):
            for x in range(3):
                source.putpixel((x, y), (30 + 40 * x, 10 + 80 * y, 0))
        exif = Image.Exif(); exif[274] = 6
        source.transpose(Image.Transpose.ROTATE_90).save(root / "oriented.png", exif=exif, icc_profile=luma.SRGB)
        Image.new("L", (2, 1), 127).save(root / "depth.png")
        Image.new("RGB", (2, 1), (0, 255, 127)).save(root / "normal.png")
        _runtime_probe_root.handle = handle
        _runtime_probe_root.path = root
    return _runtime_probe_root.path


def _rectangle_crop_probe():
    try:
        root = _runtime_probe_root()
        source = Image.new("RGBA", (4, 3))
        for y in range(3):
            for x in range(4):
                source.putpixel((x, y), (x * 60, y * 80, 0, 255))
        source.save(root / "crop.png")
        data, _ = luma.render({"version": 1, "size": [2, 1], "layers": [{"type": "image", "path": "crop.png", "crop": [1, 1, 3, 2]}]}, root, "cpu")
        expected = luma.load(root / "crop.png")[1:2, 1:3]
        if not (data.shape == (1, 2, 4) and (data == expected).all()):
            return False
        try:
            luma.render({"version": 1, "size": [1, 1], "layers": [{"type": "image", "path": "crop.png", "crop": [0, 0, 9, 1]}]}, root, "cpu")
            return False
        except ValueError:
            return True
    except Exception:
        return False


def _orientation_probe():
    try:
        root = _runtime_probe_root()
        data = luma.load(root / "oriented.png")
        with Image.open(root / "oriented.png") as raw:
            oriented = luma.png_image(luma.load(root / "oriented.png"))
        return data.shape == (2, 3, 4) and raw.size == (2, 3) and oriented.size == (3, 2) and oriented.getpixel((0, 0))[:3] == (30, 10, 0) and oriented.getpixel((2, 1))[:3] == (110, 90, 0)
    except Exception:
        return False


def _data_probe(kind, mode):
    try:
        root = _runtime_probe_root()
        values = common.load_data_png(root / f"{kind}.png", [2, 1], kind)
        if values.shape != ((1, 2) if kind == "depth" else (1, 2, 3)):
            return False
        if not common.np.isfinite(values).all() or (values < (-1 if kind == "normal" else 0)).any() or (values > 1).any():
            return False
        Image.new(mode, (1, 2)).save(root / "invalid-map.png")
        try:
            common.load_data_png(root / "invalid-map.png", [2, 1], kind)
            return False
        except ValueError:
            return True
    except Exception:
        return False


def _pixels_equal(first, second):
    """Return None on unavailable/corrupt input, rather than asserting equality."""
    try:
        if not first.is_file() or not second.is_file():
            return None
        if first.suffix.lower() == second.suffix.lower() and _file_sha(first) == _file_sha(second):
            return True
        before = luma.load(first)
        after = luma.load(second)
        return before.shape == after.shape and bool(common.np.array_equal(before, after))
    except (OSError, ValueError, TypeError, RuntimeError):
        return None


def _canonical_baseline_artifacts(manifest, path):
    """Collect declared aliases and bounded canonical baseline rendering targets.

    The canonical generator is used only as a read-only artifact inventory,
    never as proof of random code passed under a local filename. Any candidate
    match is established with numeric RGBA, not with the name alone.
    """
    result = []
    for branch in manifest.get("alternatives", []):
        if "baseline" in str(branch.get("id", "")).lower() or "baseline" in str(branch.get("recipe", "")).lower():
            result.append(branch["output"])
    trusted = _canonical_generator_bytes(path.parent.parent.name)
    if trusted is not None:
        for name in re.findall(r"[A-Za-z0-9_./-]*baseline[A-Za-z0-9_.-]*\.(?:png|jpg|jpeg)", trusted.decode("utf-8")):
            if name not in result and (path.parent / name).is_file():
                result.append(name)
    return result


def _alternative_baseline_input(manifest, path, alternative, recipe):
    """Detect a baseline payload renamed into an alternate effect source."""
    scoped = _documented_identity(manifest, recipe, path,
                                  f"alternative:{alternative['id']}", alternative["input"])
    source = _resource(path.parent.parent, path.parent, alternative["input"], "alternative.input")
    for name in _canonical_baseline_artifacts(manifest, path):
        target = _resource(path.parent.parent, path.parent, name, "baseline artifact")
        equal = _pixels_equal(source, target)
        if equal:
            # Identity is valid only for a measured, narrowly declared no-op.
            if not scoped:
                return name, scoped
        elif equal is None:
            return name, False
    return None, scoped


def _audit_branches(manifest, path, reporter):
    records = []
    alternatives = manifest.get("alternatives", [])
    reporter.check("alternates.schema", isinstance(alternatives, list), "alternatives must be an explicit array")
    for index, alternate in enumerate(alternatives if isinstance(alternatives, list) else []):
        if not isinstance(alternate, dict):
            reporter.fail(f"alternative.{index}", "must be an object")
            continue
        role = str(alternate.get("id", f"alternative-{index}"))
        is_baseline = "baseline" in role.lower() and bool(alternate.get("alternative_branch"))
        label = "baseline-alias-control" if is_baseline else "alternative-branch"
        item = {"id": role, "kind": label, "input": alternate.get("input"), "previous": alternate.get("previous"),
                "recipe": alternate.get("recipe"), "output": alternate.get("output"), "expected": alternate.get("expected"),
                "review": alternate.get("review"), "alternative_branch": alternate.get("alternative_branch")}
        try:
            if is_baseline and alternate.get("input") != manifest.get("input"):
                reporter.fail(f"baseline.{role}.source_link", "a baseline cannot replace the fixture input/source pixels")
            if not is_baseline and "baseline" in PurePosixPath(alternate["input"]).name.lower():
                raise ReviewError(f"alternative.{role}.input: baseline cannot be promoted to a new effect's input")
            for field in ("input", "previous", "output"):
                target = _resource(path.parent.parent, path.parent, alternate[field], f"alternative.{role}.{field}")
                expected = alternate.get("expected", {}).get("sha256") if field == "output" else None
                _reference_hash(reporter, family=path.parent.parent.name, case=path.parent.name, role=f"{label}.{role}.{field}",
                                path=target, expected=expected, inventory_name=alternate[field], required=(field == "output"))
            recipe_path = _resource(path.parent.parent, path.parent, alternate["recipe"], f"alternative.{role}.recipe")
            _reference_hash(reporter, path.parent.parent.name, path.parent.name, f"{label}.{role}.recipe", recipe_path, None, alternate["recipe"])
            recipe = _load_json(recipe_path)
            item["params"] = _caption_params(recipe)
            for criteria in ("numeric", "visual_evidence"):
                if criteria not in alternate.get("expected", {}):
                    reporter.optional(f"alternative.{role}.{criteria}.available", False,
                                      "source alternative has no documented numeric/visual criteria; not promoted to PASS")
            if not isinstance(alternate.get("review"), dict) or not isinstance(alternate["review"].get("status"), str):
                reporter.optional(f"alternative.{role}.review.status.available", False,
                                  "no independent/source review status is documented; preserved without promotion")
            data, events = luma.render(recipe, path.parent, "cpu")
            repeated = luma.render(recipe, path.parent, "cpu")[0]
            observed_output = _resource(path.parent.parent, path.parent, alternate["output"], "alternative.output")
            expected_png = observed_output.read_bytes() if observed_output.is_file() else None
            encoded = _png_reference(luma.png_image(data))
            exact = expected_png is not None and encoded == expected_png
            # A scoped neutral control may be reencoded by the runtime, but it
            # must preserve actual RGBA and carry the standard sRGB profile,
            # not ahash/container mask for a different result.
            if manifest.get("declared_no_op", {}).get("scope") == f"alternative:{alternate['id']}":
                with Image.open(observed_output) as verified_output:
                    expected_profile = verified_output.info.get("icc_profile")
                    exact = (expected_profile in (None, luma.SRGB)
                             and _decoded_rgba_payload(verified_output) == _decoded_rgba_payload(luma.png_image(data)))
            validation = {"source_input": alternate["input"], "recipe": alternate["recipe"],
                          "rendered_twice_cpu": True, "repeat_rgba_exact": common.np.array_equal(data, repeated),
                          "bytes_exact_with_declared_output": exact, "events": _stable_events(events)}
            item["cpu_validation"] = validation
            reporter.check(f"alternative.{role}.runtime", validation["repeat_rgba_exact"] and exact,
                           f"new effect CPU render from declared input/recipe/output: {validation}")
            inherited, scoped = _alternative_baseline_input(manifest, path, alternate, recipe)
            reporter.check(f"alternative.{role}.baseline_source", inherited is None or scoped,
                           "an alternative input must not be a renamed baseline artifact unless it is an explicitly scoped neutral control" +
                           (f"; matching artifact: {inherited}" if inherited else ""))
            input_path = _resource(path.parent.parent, path.parent, alternate["input"], "alternative.input")
            source_pixels = luma.load(input_path)
            neutral_pixels = source_pixels.shape == data.shape and common.np.array_equal(source_pixels, data)
            identity = _documented_identity(manifest, recipe, path,
                                            f"alternative:{alternate['id']}", alternate["input"])
            reporter.check(f"alternative.{role}.identity_declaration",
                           bool(identity) or not neutral_pixels,
                           "real identity without a declared scope is not a new effect; input vs CPU comparison is required even with --no-render")
            item["runtime_identity_control"] = bool(identity or neutral_pixels)
            if is_baseline:
                compared = _same_stage_pixels(manifest, path, alternate["output"])
                identity = _documented_identity(manifest, recipe, path,
                                                f"alternative:{alternate['id']}", alternate["input"])
                reporter.check(f"baseline.{role}.content_contrast", compared is False or identity,
                               "baseline output cannot match input/previous unless it is an explicit, CPU-proved neutral control")
                item["baseline_vs_input_previous"] = compared
                item["runtime_identity_control"] = bool(identity)
            records.append(item)
        except (KeyError, ReviewError, TypeError, AttributeError, OSError, RuntimeError) as exc:
            reporter.fail(f"alternative.{role}", f"invalid alternate path/JSON: {exc}")
    evidence = manifest.get("evidence", {}) if isinstance(manifest.get("evidence"), dict) else {}
    for role, filename in evidence.items():
        if not isinstance(filename, str) or not role.endswith("_recipe"):
            continue
        output_role = role[:-7] + "_output"
        if role == "edited_recipe" or output_role not in evidence:
            continue
        output_name = evidence.get(output_role)
        if not isinstance(output_name, str):
            continue
        try:
            recipe = _load_json(_resource(path.parent.parent, path.parent, filename, f"evidence.{role}"))
            records.append({"id": output_role, "kind": "recipe-linked-control", "input": manifest.get("input"),
                            "previous": manifest.get("previous"), "recipe": filename, "output": output_name,
                            "expected": None, "review": None, "params": _caption_params(recipe)})
        except ReviewError as exc:
            reporter.fail(f"control.{output_role}", str(exc))
    edited = evidence.get("edited_recipe")
    if isinstance(edited, str) and isinstance(evidence.get("edited_output"), str):
        try:
            recipe = _load_json(_resource(path.parent.parent, path.parent, edited, "evidence.edited_recipe"))
            records.insert(0, {"id": "edited-output", "kind": "mask-protected/edited-output", "input": manifest.get("input"),
                               "previous": manifest.get("previous"), "recipe": edited, "output": evidence["edited_output"],
                               "expected": None, "review": None, "params": _caption_params(recipe)})
        except ReviewError as exc:
            reporter.fail("edited.recipe", str(exc))
    return records


def _raster_value_list(value, field):
    """Adapt the documented string/list/dict backing forms without guessing links.

    Returns (path, expected SHA or None) pairs, preserving caller order and the
    declared (optional) hash. Invalid/null items are never omitted silently.
    """
    if value is None:
        return []
    result = []

    def entry(item, label):
        if isinstance(item, str):
            filename, digest = item, None
        elif isinstance(item, dict) and "path" in item:
            filename, digest = item.get("path"), item.get("sha256")
            size = item.get("dimensions")
            if size is not None and (not isinstance(size, (list, tuple)) or len(size) != 2 or
                    any(isinstance(v, bool) or not isinstance(v, int) or v <= 0 for v in size)):
                raise ReviewError(f"{field}{label}.dimensions must contain two positive integers")
        else:
            raise ReviewError(f"{field}{label}: backing entries need a raster path string/object")
        _safe_name(filename, f"{field}{label}")
        if PurePosixPath(filename).suffix.lower() not in (".png", ".jpg", ".jpeg"):
            raise ReviewError(f"{field}{label}: expected a raster image path")
        if digest is not None and (not isinstance(digest, str) or not HEX64.fullmatch(digest)):
            raise ReviewError(f"{field}{label}.sha256: expected 64 lowercase hexadecimal SHA-256")
        result.append((filename, digest, item if isinstance(item, dict) else None))

    if isinstance(value, str):
        entry(value, "")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            entry(item, f"[{index}]")
    elif isinstance(value, dict):
        if "path" in value:
            entry(value, "")
        else:
            for label, item in value.items():
                entry(item, f"[{label!r}]")
    else:
        raise ReviewError(f"{field}: expected a backing path, list/object entries, or null when absent")
    return result


def _control_evidence_paths(manifest):
    paths = []
    evidence = manifest.get("evidence", {})
    for role, value in evidence.items():
        if role in ("backings", "light_dark_backings"):
            paths.extend(path for path, _, _ in _raster_value_list(value, f"evidence.{role}"))
        elif isinstance(value, str) and (role in ("mask_overlay", "delivery", "delivery_preview", "delivery_size", "previous_delivery", "original", "contact_sheet") or role.endswith("_output")):
            paths.append(value)
    return paths


def _string_criteria(value):
    return isinstance(value, list) and bool(value) and all(isinstance(item, str) and item.strip() for item in value)


def _validate_review_object(value, field, legacy_required=False):
    if not isinstance(value, dict):
        raise ReviewError(f"{field}: expected an evidence review object")
    legacy_criteria = "status" not in value and legacy_required and _string_criteria(value.get("required"))
    if not legacy_criteria and (not isinstance(value.get("status"), str) or not value["status"].strip()):
        raise ReviewError(f"{field}.status: expected a real review status string")
    for name in ("reviewer", "date", "notes"):
        if value.get(name) is not None and (not isinstance(value[name], str) or not value[name].strip()):
            raise ReviewError(f"{field}.{name}: expected a nonempty string or explicit null")


def _canonical_generator_bytes(family):
    source = DEFAULT_FIXTURES / family / "generate.py"
    return source.read_bytes() if source.is_file() else None


def _generator_anchor(manifest, path, reporter, family):
    """Anchor the complete generator, never merely a copied CC0 header/hash.

    Canonical installed-family bytes and sha256 bind every alias. Literal
    case/input/output/recipe strings are not a fallback. No declared generator
    is ever executed by this validator; unknown generators cannot self-certify.
    """
    generator = manifest.get("generator", {})
    if not isinstance(generator, dict):
        return
    try:
        entry = _resource(path.parent.parent, path.parent, generator.get("entry"), "generator.entry", True)
        if entry != path.parent.parent / "generate.py":
            raise ReviewError("generator must resolve to the installed family ../generate.py or generate.py alias")
        canonical = _canonical_generator_bytes(family)
        known = canonical is not None and entry.read_bytes() == canonical
        expected_sha = _sha_bytes(canonical) if canonical is not None else None
        reporter.check("generator.artifact_anchor", known,
                       "exact bytes of the canonical installed family generate.py are required; arbitrary code and copied CC0 are not anchors")
        anchors = []
        for sibling in sorted(path.parent.parent.glob("*/manifest.json")):
            try:
                other = json.loads(sibling.read_text(encoding="utf-8"))
                other_gen = other.get("generator", {})
                sibling_entry = _resource(sibling.parent.parent, sibling.parent, other_gen.get("entry"), "sibling generator.entry", True)
                if sibling_entry.resolve() == entry.resolve():
                    anchors.append((other_gen.get("sha256"), sibling_entry.read_bytes()))
            except (ReviewError, OSError, ValueError, AttributeError, TypeError) as exc:
                reporter.fail("generator.sibling_anchor", f"{sibling}: {exc}")
        reporter.check("generator.sibling_anchor", bool(anchors) and expected_sha is not None
                       and all(digest == expected_sha and body == canonical for digest, body in anchors),
                       f"{len(anchors)} sibling entries share exactly canonical generator bytes and sha256 {expected_sha}")
    except (ReviewError, OSError, UnicodeError, ValueError, AttributeError, KeyError, TypeError) as exc:
        reporter.fail("generator.artifact_anchor", str(exc))


def _validate_manifest_shape(manifest, path):
    """Validate nested metadata types before any access can produce a traceback."""
    def fail(field, expected):
        value = manifest.get(field) if isinstance(manifest, dict) else manifest
        raise ReviewError(f"{path.parent.parent.name}/{path.parent.name}/manifest.json: {field}: expected {expected}; observed {value!r}")

    def mapping(field, optional=False):
        if field not in manifest and optional:
            return {}
        if not isinstance(manifest.get(field), dict):
            fail(field, "a JSON object")
        return manifest[field]

    def text(field, owner=None, optional=False):
        record = manifest if owner is None else owner
        value = record.get(field)
        if value is None and optional:
            return None
        if not isinstance(value, str) or not value.strip():
            fail(field, "a nonempty string")
        return value

    def sha(value, field):
        if not isinstance(value, str) or not HEX64.fullmatch(value):
            raise ReviewError(f"{path.parent.parent.name}/{path.parent.name}/manifest.json: {field}: required 64 lowercase hexadecimal SHA-256, observed {value!r}")
        return value

    def size(value, field):
        if (not isinstance(value, (list, tuple)) or len(value) != 2 or
                any(isinstance(item, bool) or not isinstance(item, int) or item <= 0 for item in value)):
            raise ReviewError(f"{path.parent.parent.name}/{path.parent.name}/manifest.json: {field}: expected two positive integer dimensions")
        return list(value)

    if not isinstance(manifest, dict):
        raise ReviewError(f"{path.name}: expected a JSON object manifest")
    for field in ("schema_version", "id", "family", "title", "origin", "license_permission",
                  "attribution", "generator", "seed", "input", "previous", "recipe", "output",
                  "expected", "evidence", "review", "alternatives"):
        if field not in manifest:
            fail(field, "required metadata, not a missing/optional field")
    if manifest["schema_version"] != 1 or isinstance(manifest["schema_version"], bool):
        fail("schema_version", "integer 1")
    if manifest["id"] != path.parent.name or not isinstance(manifest["id"], str) or not SAFE_ID.fullmatch(manifest["id"]):
        fail("id", f"the real fixture ID {path.parent.name!r}")
    if manifest["family"] != path.parent.parent.name or manifest["family"] not in FAMILIES:
        fail("family", f"the real family {path.parent.parent.name!r}")
    text("title"); text("attribution")
    origin = mapping("origin")
    for field in ("kind", "creator", "description"):
        if not isinstance(origin.get(field), str) or not origin[field].strip():
            fail(f"origin.{field}", "a nonempty string")
    license_info = mapping("license_permission")
    for field in ("spdx", "permission", "evidence"):
        if not isinstance(license_info.get(field), str) or not license_info[field].strip():
            fail(f"license_permission.{field}", "a nonempty string")
    generator = mapping("generator")
    if generator.get("entry") not in ("generate.py", "../generate.py"):
        fail("generator.entry", "trusted family ../generate.py (generate.py alias is allowed)")
    if generator.get("variant") != path.parent.name:
        fail("generator.variant", path.parent.name)
    if not isinstance(generator.get("command"), str) or not generator["command"].strip():
        fail("generator.command", "a reproducible generation command")
    if generator.get("algorithm_version") != 1 or isinstance(generator.get("algorithm_version"), bool):
        fail("generator.algorithm_version", "integer algorithm version 1")
    sha(generator.get("sha256"), "generator.sha256")
    if (not isinstance(manifest["seed"], int) or isinstance(manifest["seed"], bool) or
            not 0 <= manifest["seed"] <= 2**32 - 1):
        fail("seed", "an unsigned uint32 integer seed")
    for field in ("input", "previous", "recipe", "output"):
        _safe_name(text(field), field)
    expected = mapping("expected")
    size(expected.get("size"), "expected.size")
    sha(expected.get("sha256"), "expected.sha256")
    for field in ("numeric", "visual_evidence"):
        if not _string_criteria(expected.get(field)):
            fail(f"expected.{field}", "a nonempty explicit list of assertion/criteria strings")
    source_hashes = mapping("source_sha256", optional=True)
    for filename in source_hashes:
        _safe_name(filename, "source_sha256.filename")
    if "input_sha256" in manifest:
        sha(manifest["input_sha256"], "input_sha256")
    elif manifest["input"] not in source_hashes:
        fail("input_sha256", "a digest for the real primary input")
    if "input_sha256" in manifest and manifest["input"] in source_hashes:
        if source_hashes[manifest["input"]] != manifest["input_sha256"]:
            fail("source_sha256[input]", "the same real input digest as input_sha256")
    for filename, digest in source_hashes.items():
        sha(digest, f"source_sha256[{filename!r}]")
    if "previous_sha256" in manifest:
        sha(manifest["previous_sha256"], "previous_sha256")
    evidence = mapping("evidence")
    for field in ("previous_recipe", "original_recipe", "edited_recipe", "edited_output", "original", "contact_sheet"):
        if field in evidence and evidence[field] is not None:
            _safe_name(text(field, evidence), f"evidence.{field}")
    if "delivery_dimensions" in evidence and evidence["delivery_dimensions"] is not None:
        size(evidence["delivery_dimensions"], "evidence.delivery_dimensions")
    for role in ("backings", "light_dark_backings"):
        value = evidence.get(role)
        try:
            _raster_value_list(value, f"evidence.{role}")
        except ReviewError as exc:
            fail(f"evidence.{role}", str(exc))
    for field in ("mask_overlay", "delivery", "delivery_preview", "delivery_size", "previous_delivery"):
        if evidence.get(field) is not None:
            _safe_name(text(field, evidence), f"evidence.{field}")
    native = evidence.get("native_crops")
    if not isinstance(native, list) or any(not isinstance(name, str) or not name.strip() for name in native):
        fail("evidence.native_crops", "a list of raster path strings")
    for name in native:
        _safe_name(name, "evidence.native_crops entry")
    if "crop_boxes_native" in evidence:
        boxes = evidence["crop_boxes_native"]
        if not isinstance(boxes, dict):
            fail("evidence.crop_boxes_native", "an object keyed by declared review crop, not a wrong/null type")
        for name, box in boxes.items():
            if name not in native:
                fail(f"evidence.crop_boxes_native[{name!r}]", "a matching declared native crop")
            if (not isinstance(box, (list, tuple)) or len(box) != 4 or
                    any(isinstance(value, bool) or not isinstance(value, int) or value < 0 for value in box)):
                fail(f"evidence.crop_boxes_native[{name!r}]", "four nonnegative integer coordinates; ABSENT metadata is not malformed")
            if box[2] <= box[0] or box[3] <= box[1]:
                fail(f"evidence.crop_boxes_native[{name!r}]", "positive width and height; present-but-inverted is invalid")
    protection = mapping("protection", optional=True)
    for name, record in protection.items():
        _safe_name(name, "protection filename")
        if not isinstance(record, dict):
            fail(f"protection[{name!r}]", "a mask/provenance object")
        sha(record.get("sha256"), f"protection[{name!r}].sha256")
    auxiliaries = mapping("auxiliary_inputs", optional=True)
    for name, record in auxiliaries.items():
        if not isinstance(record, dict):
            fail(f"auxiliary_inputs.{name}", "an object with real path/digest")
        _safe_name(record.get("path"), f"auxiliary_inputs.{name}.path")
        sha(record.get("sha256"), f"auxiliary_inputs.{name}.sha256")
        if "dimensions" in record:
            dimensions = record["dimensions"]
            if not isinstance(dimensions, dict):
                fail(f"auxiliary_inputs.{name}.dimensions", "oriented/raw dimensions object")
            for kind in ("raw", "oriented"):
                if kind in dimensions:
                    size(dimensions[kind], f"auxiliary_inputs.{name}.dimensions.{kind}")
            if "exif_orientation" in dimensions and (isinstance(dimensions["exif_orientation"], bool) or
                    not isinstance(dimensions["exif_orientation"], int) or not 1 <= dimensions["exif_orientation"] <= 8):
                fail(f"auxiliary_inputs.{name}.dimensions.exif_orientation", "integer EXIF orientation 1..8")
            if "icc" in dimensions and (not isinstance(dimensions["icc"], str) or not dimensions["icc"].strip()):
                fail(f"auxiliary_inputs.{name}.dimensions.icc", "a documented ICC/color-tag description")
    review = mapping("review")
    _validate_review_object(review, "review")
    alternatives = manifest["alternatives"]
    if not isinstance(alternatives, list):
        fail("alternatives", "a list, including an empty list")
    for index, alternative in enumerate(alternatives):
        if not isinstance(alternative, dict):
            fail(f"alternatives[{index}]", "an alternative branch object")
        prefix = f"alternatives[{index}]"
        if not isinstance(alternative.get("id"), str) or not alternative["id"].strip():
            fail(prefix + ".id", "a stable branch identifier")
        for field in ("input", "previous", "recipe", "output"):
            if not isinstance(alternative.get(field), str) or not alternative[field].strip():
                fail(prefix + "." + field, "a nonempty relative path")
            _safe_name(alternative[field], prefix + "." + field)
        alternate_expected = alternative.get("expected")
        if not isinstance(alternate_expected, dict):
            fail(prefix + ".expected", "expected size/hash metadata")
        size(alternate_expected.get("size"), prefix + ".expected.size")
        sha(alternate_expected.get("sha256"), prefix + ".expected.sha256")
        for name in ("numeric", "visual_evidence"):
            if name in alternate_expected and not _string_criteria(alternate_expected[name]):
                fail(prefix + ".expected." + name, "a nonempty explicit list of assertion strings; ABSENT is unavailable, not PASS")
        if alternative.get("review") is not None:
            _validate_review_object(alternative["review"], prefix + ".review", legacy_required=True)
        if "alternative_branch" in alternative and not isinstance(alternative["alternative_branch"], bool):
            fail(prefix + ".alternative_branch", "a real boolean, not a string flag")
        is_baseline = "baseline" in alternative["id"].lower() or "baseline" in alternative["output"].lower() or "baseline" in alternative["recipe"].lower()
        if is_baseline and alternative.get("alternative_branch") is not True:
            fail(prefix + ".alternative_branch", "true for a truthful baseline alias")
        if not alternative.get("alternative_branch") and alternative["input"] != manifest["input"] and "baseline" in alternative["input"].lower():
            fail(prefix + ".input", "input/source, never a baseline substituted as primary input")
    noop = manifest.get("declared_no_op")
    if noop is not None and (not isinstance(noop, dict) or
                             not isinstance(noop.get("reason"), str) or not noop["reason"].strip() or
                             not isinstance(noop.get("scope"), str) or not noop["scope"].startswith(("edited-output:", "alternative:"))):
        fail("declared_no_op", "an explicit reason and exact edited-output:<path> or alternative:<id> scope")


def _validate_recipe_contract(recipe, family, input_name, allowed_sources, allow_identity=False, disallowed_sources=()):

    """Validate editable layers and declared effect-source bindings.

    Flagship operations can act on a previous stage or a declared auxiliary
    input. Their filenames may not introduce an undocumented baseline/control
    as a substitute for the original source or for the root SHA-protected data.
    """
    if recipe.get("version") != 1 or isinstance(recipe.get("version"), bool):
        raise ReviewError("editable recipe requires integer version 1")
    if (not isinstance(recipe.get("size"), (list, tuple)) or len(recipe["size"]) != 2 or
            any(isinstance(value, bool) or not isinstance(value, int) or value <= 0 for value in recipe["size"])):
        raise ReviewError("editable recipe.size must contain two positive dimensions")
    layers = recipe.get("layers")
    if not isinstance(layers, list) or not layers or any(not isinstance(layer, dict) for layer in layers):
        raise ReviewError("editable recipe.layers must be a nonempty list of objects")
    declarations = set(allowed_sources)
    if input_name not in declarations:
        raise ReviewError(f"{input_name!r}: primary manifest input must be declared in this stage DAG")
    operations = []
    for index, layer in enumerate(layers):
        if layer.get("type") not in ("image", "graphic"):
            raise ReviewError(f"recipe.layers[{index}]: expected image/graphic stage, not {layer.get('type')!r}")
        _safe_name(layer.get("path"), f"recipe.layers[{index}].path")
        if not isinstance(layer.get("operations", []), list):
            raise ReviewError("recipe layer.operations must be a list")
        for operation in layer.get("operations", []):
            if not isinstance(operation, dict) or not isinstance(operation.get("op"), str):
                raise ReviewError("recipe operations must be objects with string IDs")
            operations.append((index, layer, operation))
    effect_operations = [entry for entry in operations if entry[2]["op"].startswith("flagship.")]
    if not allow_identity and not any(entry[2]["op"].startswith(f"flagship.{family}.") for entry in effect_operations):
        raise ReviewError(f"recipe must expose an editable flagship.{family} operation rather than a substituted stage")
    for index, layer, operation in effect_operations:
        source = layer.get("path")
        if source in disallowed_sources:
            raise ReviewError(f"layer {index}: generated review/control image {source!r} cannot become a new effect source")
        if source not in declarations:
            raise ReviewError(f"undeclared effect source at layer {index}: {source!r}; allowed paths are {sorted(declarations)!r}")
        if "baseline" in PurePosixPath(source).name.lower() and source != input_name:
            raise ReviewError(f"layer {index}: baseline cannot substitute the new effect's real source")
        _registry.validate(operation)
    return recipe


def _validate_declared_crop_boxes(manifest, path):
    """Reject malformed or out-of-stage boxes before producing any review output."""
    evidence = manifest.get("evidence", {}) if isinstance(manifest.get("evidence"), dict) else {}
    boxes = evidence.get("crop_boxes_native", {})
    if boxes is None:
        return
    if not isinstance(boxes, dict):
        raise ReviewError(f"{path.name}: crop_boxes_native must be an object keyed by review image")
    for filename, box in boxes.items():
        if filename not in evidence.get("native_crops", []):
            raise ReviewError(f"{path.name}: crop box has no declared native_crops entry: {filename}")
        for role, field in (("current", "output"), ("previous", "previous")):
            stage_path = _resource(path.parent.parent, path.parent, manifest[field], field)
            info = _image_info(stage_path)
            if not info.get("exists") or info.get("error"):
                # Do not turn a corrupt required image into a geometry exception.
                # The mandatory exists/decodes/hash checks in _audit_recipe reject it
                # explicitly; no replacement stream or partial crop is used here.
                continue
            # Dimensions are checked from the actual streamed image, cropped only
            # after this entire declaration set has passed without clamping.
            with Image.open(stage_path) as source:
                size = ImageOps.exif_transpose(source).size
            _validate_crop_box(box, size, filename, role)
            _review_crop_scale(box[2] - box[0], box[3] - box[1])


def _adapt_evidence(manifest, path, reporter, branches, outdir, repo):
    """Collect real raster roles explicitly; never substitute a render for its source."""
    family, case = path.parent.parent.name, path.parent.name
    evidence = manifest.get("evidence", {}) if isinstance(manifest.get("evidence"), dict) else {}
    entries = []
    seen = set()

    def add(role, filename, recipe=None, data_png=False, kind="evidence"):
        key = (role, filename)
        if key in seen:
            return
        seen.add(key)
        try:
            target = _resource(path.parent.parent, path.parent, filename, f"evidence.{role}")
            info = _image_info(target)
            if info.get("error") or not info.get("exists"):
                reporter.fail(f"sheet.{role}.image", f"{filename}: {info.get('error', 'missing')}")
                return
            image = _load_display(target, data_png)
            entries.append({"id": f"{case}-{len(entries):02d}", "role": role, "path": filename, "kind": kind,
                            "image": image, "info": info, "params": _caption_params(recipe) if recipe else []})
        except (ReviewError, OSError, ValueError) as exc:
            reporter.fail(f"sheet.{role}.decode", f"{filename}: {exc}")

    add("input/source", manifest["input"], kind="input")
    # Input is a real first source layer; original oriented composites and previous
    # stages remain separate, especially for COL-03/STY-03/OPT-03/GRA-03.
    if isinstance(evidence.get("original"), str):
        add("original/oriented evidence", evidence["original"], kind="original")
    add("previous/before", manifest["previous"], kind="previous")
    primary = _load_json(_resource(path.parent.parent, path.parent, manifest["recipe"], "recipe"))
    add("current output/after", manifest["output"], primary, kind="current")
    for branch in branches:
        if branch.get("output"):
            add(f"{branch['kind']}: {branch['id']}", branch["output"], kind=branch["kind"])
    # Raw non-color data is displayed after EXIF only, without ICC/sRGB conversion.
    for name in manifest.get("source_sha256", {}):
        lower = name.lower()
        if any(word in lower for word in ("depth", "normal")) and name.lower().endswith(".png"):
            add("non-color data (EXIF only): " + name, name, data_png=True, kind="data-map")
    if isinstance(evidence.get("mask_overlay"), str):
        add("mask-protected overlay", evidence["mask_overlay"], kind="mask-control")
    for role in ("backings", "light_dark_backings"):
        for index, (filename, _, _) in enumerate(_raster_value_list(
                evidence.get(role), f"evidence.{role}")):
            add(f"{role}[{index}] / declared background control", filename, kind="backing-control")
    for role, kind in (("delivery", "delivery"), ("delivery_preview", "delivery"),
                       ("delivery_size", "delivery"), ("previous_delivery", "previous-delivery")):
        if isinstance(evidence.get(role), str):
            add(f"{role} (actual CLI dimensions)", evidence[role], kind=kind)
    native = evidence.get("native_crops")
    reporter.check("evidence.native_crops", isinstance(native, list) and bool(native), "at least one stored native review crop")
    boxes = evidence.get("crop_boxes_native", {})
    if isinstance(native, list):
        for index, filename in enumerate(native):
            if not isinstance(filename, str):
                reporter.fail(f"evidence.native_crops[{index}]", "must be a relative raster path")
                continue
            box = boxes.get(filename) if isinstance(boxes, dict) else None
            valid_box = (isinstance(box, list) and len(box) == 4 and all(isinstance(v, int) and not isinstance(v, bool) for v in box)
                         and box[0] >= 0 and box[1] >= 0 and box[2] > box[0] and box[3] > box[1])
            label = f"native crop: {filename}" + (f" | box {box}" if valid_box else " | coordinate box UNAVAILABLE")
            if not valid_box:
                reporter.optional(f"crop_coordinates.{filename}", False,
                                  f"{path.name}: native crop exists but native [left,top,right,bottom] metadata is absent; no coordinates invented")
            if valid_box:
                output_path = _resource(path.parent.parent, path.parent, manifest["output"], "output")
                previous_path = _resource(path.parent.parent, path.parent, manifest["previous"], "previous")
                output_info = _image_info(output_path)
                if output_info.get("error") or not output_info.get("exists"):
                    # output.exists/output.decodes already carries the exact error;
                    # never turn a known corrupt reference into a later traceback.
                    continue
                with Image.open(output_path) as source:
                    oriented_size = ImageOps.exif_transpose(source).size
                _validate_crop_box(box, oriented_size, filename, "current")
                for base_role, base_path in (("previous", previous_path), ("current", output_path)):
                    stage_info = _image_info(base_path)
                    if not stage_info.get("exists") or stage_info.get("error"):
                        # Required-stage failures are already precisely audited.
                        # Never substitute another stage or produce a partial crop.
                        continue
                    target = outdir / "crops" / family / case / f"{index:02d}-box{box[0]}-{box[1]}-{box[2]}-{box[3]}-{base_role}-zoom.png"
                    if target.exists() or target.is_symlink():
                        raise ReviewError(f"refusing unknown crop destination reuse: {target}")
                    labeled, crop_metadata = _make_review_crop(base_path, box, case, base_role, filename)
                    _write_new(target, _png_bytes(labeled))
                    asset = crop_metadata | {"path": _relative(target, outdir), "path_base": "generated",
                                             "role": f"native-{base_role}",
                                             "exists": True, "sha256": _file_sha(target),
                                             "width": labeled.width, "height": labeled.height}
                    reporter.assets.append(asset)
            add(label, filename, kind="native-stored")
    generated_boxes = len([asset for asset in reporter.assets if asset.get("stored_reference")])
    declared_boxes = len([name for name in native or [] if isinstance(boxes, dict) and boxes.get(name) is not None])
    reporter.check("evidence.generated_native_crops", generated_boxes == 2 * declared_boxes,
                   f"generated {generated_boxes}/{2 * declared_boxes} stage PNGs; each of {declared_boxes} declared regions is complete")
    # Zoom-independent original file link (with original digest) is retained in
    # the report; this new sheet must not be mistaken for a previously reviewed file.
    if isinstance(evidence.get("contact_sheet"), str):
        original_sheet = _resource(path.parent.parent, path.parent, evidence["contact_sheet"], "evidence.contact_sheet")
        _reference_hash(reporter, family, case, "original-contact-sheet", original_sheet, None, evidence["contact_sheet"])
    return entries


def _sheet(entries, family, case, manifest, branch_records, outdir, repo):
    """Lay out measured rows: neither captions nor crops are clipped by a tile."""
    margin = 24
    native = [entry for entry in entries if entry["kind"] == "native-stored"]
    # Wide stored review pairs get their own full-width rows.  Their pixels are
    # never squeezed behind the right edge of a three-column contact cell.
    width = max(1500, max((entry["image"].width + 2 * margin + 20 for entry in native), default=0))
    tile_w = (width - 2 * margin - 24) // 3
    ordinary = [entry for entry in entries if entry["kind"] != "native-stored" and entry["image"].width <= tile_w - 16]
    native.extend(entry for entry in entries if entry["kind"] != "native-stored" and entry["image"].width > tile_w - 16)
    font = _font(12)
    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))

    def captions(entry):
        result = [entry["role"], entry["path"], *entry["params"]]
        if "baseline" in entry["role"]:
            result.append("independent effect baseline; never input/source")
        if entry["kind"] == "native-stored":
            result.append("stored crop at native scale; declared boxes only; enlarged review pairs may originate before delivery resizing")
        return " | ".join(result)

    def measure(entry, cell_width, height_limit=None):
        lines = _wrap(probe, captions(entry), font, cell_width - 16)
        caption_height = max(28, len(lines) * HEIGHT)
        available_width = cell_width - 16
        scale_limit = available_width // entry["image"].width
        if height_limit is not None:
            scale_limit = min(scale_limit, height_limit // entry["image"].height)
        scale = max(1, scale_limit)
        pixel_width = entry["image"].width * scale
        pixel_height = entry["image"].height * scale
        return caption_height, scale, pixel_width, pixel_height

    rows = []
    for start in range(0, len(ordinary), 3):
        group = ordinary[start:start + 3]
        measured = [measure(entry, tile_w, 600) for entry in group]
        row_height = max(caption + HEIGHT + height + 32 for caption, scale, w, height in measured)
        rows.append((False, group, measured, row_height))
    for entry in native:
        row_width = width - 2 * margin
        measured = measure(entry, row_width)
        row_height = measured[0] + HEIGHT + measured[3] + 32
        rows.append((True, [entry], [measured], row_height))
    title_height, footer_height = 170, 68
    sheet = Image.new("RGB", (width, title_height + sum(row[3] for row in rows) + footer_height), BACKGROUND)
    draw = ImageDraw.Draw(sheet)
    draw.rectangle((0, 0, width, 5), fill=ACCENT)
    draw.text((margin, 18), f"HelixLuma / {family} / {case} - deterministic visual review sheet", font=_font(22, True), fill=FOREGROUND)
    draw.text((margin, 51), "Native / integer nearest-neighbor enlargement ONLY. Checkerboard = stored alpha. Every scale is exact and local to its tile.",
              font=_font(13), fill=MUTED)
    _text(draw, (margin, 78), f"{manifest.get('title', case)} | generator={manifest.get('generator', {}).get('variant', 'UNRECORDED')} seed={manifest.get('seed', 'UNRECORDED')}"
          f" | tool v{VERSION} | visual inspection NOT PERFORMED by this generator", width - margin * 2, _font(14), FOREGROUND)
    _text(draw, (margin, 119), f"origin={manifest.get('origin', {}).get('kind', 'MISSING')} license={manifest.get('license_permission', {}).get('spdx', 'MISSING')}"
          f" | {manifest.get('attribution', 'MISSING ATTRIBUTION')}", width - margin * 2, _font(12), MUTED, max_lines=2)
    y = title_height
    for full_width, group, measured, row_height in rows:
        for index, (entry, dimensions) in enumerate(zip(group, measured)):
            cell_width = width - 2 * margin if full_width else tile_w
            x = margin if full_width else margin + index * (tile_w + 12)
            draw.rectangle((x, y, x + cell_width, y + row_height - 10), fill=(18, 23, 30), outline=(52, 65, 78))
            caption_height, scale, pixel_width, pixel_height = dimensions
            _text(draw, (x + 8, y + 7), captions(entry), cell_width - 16, font, FOREGROUND)
            draw.text((x + 8, y + caption_height),
                      f"{entry['image'].width}x{entry['image'].height}px * {scale} nearest | 1 encoded px = {scale} sheet px",
                      font=_font(11, True), fill=ACCENT)
            image = entry["image"].resize((pixel_width, pixel_height), Image.Resampling.NEAREST)
            image_x = x + 8 + (cell_width - 16 - pixel_width) // 2
            image_y = y + caption_height + HEIGHT + 10
            draw.rectangle((image_x, image_y, image_x + pixel_width, image_y + pixel_height), outline=(61, 76, 89))
            sheet.paste(image, (image_x, image_y))
        y += row_height
    footer = "unavailable evidence is labeled, not passed as visually reviewed; saved artifact quality still requires view_image/independent QA."
    draw.line((margin, sheet.height - 60, width - margin, sheet.height - 60), fill=(66, 80, 94), width=1)
    draw.text((margin, sheet.height - 49), footer, font=_font(12), fill=MUTED)
    draw.text((margin, sheet.height - 27), f"HelixLuma visual_review.py v{VERSION} / schema {SCHEMA_VERSION} / deterministic sRGB PNG / CPU",
              font=_font(12, True), fill=FOREGROUND)
    return sheet


def _case_report(manifest, path, family, reporter, branches, entries, sheet_path, sheet, render_report):
    failing = [item["name"] + ": " + item["detail"] for item in reporter.checks if item["status"] == "fail"]
    unavailable = [item["name"] + ": " + item["detail"] for item in reporter.checks if item["status"] == "unavailable"]
    return {
        "family": family, "case": path.parent.name, "title": manifest.get("title"),
        "source_manifest": f"{family}/{path.parent.name}/manifest.json", "provenance": {
            "origin": manifest.get("origin"), "license_permission": manifest.get("license_permission"),
            "attribution": manifest.get("attribution"), "generator": manifest.get("generator"), "seed": manifest.get("seed"),
            "original_review": copy.deepcopy(manifest.get("review")), "original_runtime": copy.deepcopy(manifest.get("runtime")),
            **({"declared_no_op": copy.deepcopy(manifest["declared_no_op"])} if manifest.get("declared_no_op") is not None else {}),
        },
        "effect_parameters": _caption_params(_load_json(path.parent / manifest["recipe"])),
        "alternatives_and_controls": branches,
        "valid": not failing,
        "complete_evidence": not failing and not unavailable,
        "failing_checks": failing, "unavailable": unavailable,
        "checks": reporter.checks, "linked_paths": reporter.assets,
        "counts": {"checks": len(reporter.checks), **reporter.counts(), "linked_paths": len(reporter.assets),
                   "alternatives_and_controls": len(branches), "sheet_tiles": len(entries)},
        "fresh_primary_cpu_render": render_report,
        "review": {"status": "excluded-origin-or-license" if sheet_path is None else "not-performed",
                   "image_inspection": False,
                   "required_next": ("Resolve origin/license evidence; no image is exported" if sheet_path is None else
                                     f"Open {_relative(sheet_path, sheet_path.parents[2])} plus ../crops in River view_image; this program cannot judge visual quality.")},
        "new_contact_sheet": ({"path": sheet_path.as_posix(), "relative_path": "", "sha256": _file_sha(sheet_path),
                               "width": sheet.width, "height": sheet.height, "sampling": "integer nearest-neighbor; per-tile exact scale printed",
                               "color_space": "sRGB after existing Luma ICC/EXIF import; raw data maps EXIF-only"}
                              if sheet_path is not None else None),
    }


def _validate_case_recipes(manifest, path):
    """Prove editable recipes and edited/control provenance before producing proof."""
    declaration = manifest.get("declared_no_op")
    declared_scope = declaration.get("scope") if isinstance(declaration, dict) else None

    def read(field, input_name, previous_name, identity_scope=None):
        recipe = _load_json(_resource(path.parent.parent, path.parent, field, "recipe"))
        declarations = {manifest["input"], manifest["previous"], *(manifest.get("source_sha256") or {}),
                        *(record["path"] for record in (manifest.get("auxiliary_inputs") or {}).values()), previous_name}
        # The role is decisive. A genuine primary input/previous can be evidence
        # itself (including a scoped no-op alias), but generated review controls
        # must not become effect sources merely by being added to the DAG.
        primary_stages = {manifest["input"], manifest["previous"]}
        control_paths = set(_control_evidence_paths(manifest)) - primary_stages
        return _validate_recipe_contract(recipe, path.parent.parent.name, input_name, declarations,
                                         allow_identity=identity_scope is not None and declared_scope == identity_scope,
                                         disallowed_sources=control_paths)

    primary = read(manifest["recipe"], manifest["input"], manifest["previous"])
    if primary["size"] != manifest["expected"]["size"]:
        raise ReviewError(f"{path.name}: primary recipe.size does not match expected.size")
    for index, alternate in enumerate(manifest["alternatives"]):
        scope = f"alternative:{alternate['id']}"
        branch = read(alternate["recipe"], alternate["input"], alternate["previous"], scope)
        if branch["size"] != alternate["expected"]["size"]:
            raise ReviewError(f"{path.name}: alternatives[{index}] recipe.size differs from expected.size")
        if "baseline" in PurePosixPath(alternate["input"]).name.lower() or declared_scope == scope:
            if not _documented_identity(manifest, branch, path, scope, alternate["input"]):
                raise ReviewError(f"{path.name}: alternative {alternate['id']} is not CPU/bitwise identity across declared input, neutral render and output artifact")
    evidence = manifest["evidence"]
    if "edited_output" in evidence or "edited_recipe" in evidence:
        if "edited_output" not in evidence or "edited_recipe" not in evidence:
            raise ReviewError(f"{path.name}: edited output and editable edited recipe must both be declared")
        scope = f"edited-output:{evidence['edited_output']}"
        edited_recipe = read(evidence["edited_recipe"], manifest["input"], manifest["previous"], scope)
        if declared_scope == scope and not _documented_identity(manifest, edited_recipe, path, scope, manifest["input"]):
            raise ReviewError(f"{path.name}: declared no-op is not CPU/bitwise identity with the declared input")
        edited_path = _resource(path.parent.parent, path.parent, evidence["edited_output"], "evidence.edited_output")
        edited_digest = _file_sha(edited_path) if edited_path.is_file() else None
        stages = [manifest["input"], manifest["previous"], manifest["output"],
                  *[branch["output"] for branch in manifest["alternatives"]]]
        collisions = []
        for name in stages:
            stage_path = _resource(path.parent.parent, path.parent, name, "control comparison")
            if edited_digest is not None and stage_path.is_file() and _file_sha(stage_path) == edited_digest:
                collisions.append(name)
        if collisions and not _documented_identity(manifest, edited_recipe, path, scope, manifest["input"]):
            raise ReviewError(f"{path.name}: edited output duplicates another stage without a real declared no-op: {collisions}")
        if "edited_sha256" in evidence:
            if not isinstance(evidence["edited_sha256"], str) or not HEX64.fullmatch(evidence["edited_sha256"]):
                raise ReviewError(f"{path.name}: edited_sha256 must be a 64-character hexadecimal string")
            if _file_sha(edited_path) != evidence["edited_sha256"]:
                raise ReviewError(f"{path.name}: edited output digest differs from edited_sha256")


def _identity_output_name(manifest, scope):
    """Resolve the unique target covered by a declared no-op scope."""
    evidence = manifest.get("evidence", {})
    if scope == f"edited-output:{evidence.get('edited_output')}":
        return evidence["edited_output"]
    if scope.startswith("alternative:"):
        outputs = [entry["output"] for entry in manifest.get("alternatives", [])
                   if f"alternative:{entry.get('id')}" == scope]
        return outputs[0] if len(outputs) == 1 else None
    return None


def _decoded_rgba_payload(image):
    """Return raw RGBA pixel bytes in the runtime orientation, not PNG metadata."""
    return ImageOps.exif_transpose(image).convert("RGBA").tobytes()


def _documented_identity(manifest, recipe, path, scope, input_name):
    """Prove source, two CPU renders and declared output are the same identity.

    This is a content check, not an operation-name or SHA-only check. In
    particular, a neutral render cannot excuse an arbitrary edited artifact.
    Only the explicitly scoped control is considered; no source is written.
    """
    declaration = manifest.get("declared_no_op")
    if (not isinstance(declaration, dict) or not isinstance(declaration.get("reason"), str)
            or not declaration["reason"].strip() or declaration.get("scope") != scope):
        return False
    output_name = _identity_output_name(manifest, scope)
    if output_name is None:
        return False
    try:
        source_path = _resource(path.parent.parent, path.parent, input_name, f"no-op.{scope}.input")
        output_path = _resource(path.parent.parent, path.parent, output_name, f"no-op.{scope}.output")
        before = luma.load(source_path).copy()
        actual, _ = luma.render(recipe, path.parent, "cpu")
        repeat, _ = luma.render(recipe, path.parent, "cpu")
        edited = luma.load(output_path).copy()
        if not (before.shape == actual.shape == repeat.shape == edited.shape
                and common.np.array_equal(before, actual)
                and common.np.array_equal(before, repeat)
                and common.np.array_equal(before, edited)):
            return False
        if output_path.suffix.lower() != '.png':
            return False
        info = _image_info(output_path)
        if (info.get("error") or info.get("bit_depth") != 8 or info.get("png_color_type") != 6
                or info.get("mode") != "RGBA"):
            return False
        # A neutral render need not conserve container/profile bytes. Compare
        # exact raw RGBA and validate the standard output profile really present.
        with Image.open(output_path) as artifact:
            artifact_profile = artifact.info.get("icc_profile")
            if artifact_profile is not None and artifact_profile != luma.SRGB:
                return False
            artifact_pixels = _decoded_rgba_payload(artifact)
        actual_pixels = _decoded_rgba_payload(luma.png_image(actual))
        return artifact_pixels == actual_pixels and artifact_pixels == _decoded_rgba_payload(luma.png_image(before))
    except (OSError, ValueError, TypeError, KeyError, RuntimeError):
        return False


def _same_stage_pixels(manifest, path, candidate):
    """Compare RGBA numerics against real input/previous, not just filenames."""
    try:
        result = []
        for field in ("input", "previous"):
            source = _resource(path.parent.parent, path.parent, manifest[field], field)
            other = _resource(path.parent.parent, path.parent, candidate, "baseline.candidate")
            if not source.is_file() or not other.is_file():
                return None
            result.append(common.np.array_equal(luma.load(source), luma.load(other)))
        return any(result)
    except (OSError, ValueError, TypeError):
        return None


def build(fixtures_root=DEFAULT_FIXTURES, outdir=None, families=None, cases=None, repo=None, render=True):
    """Validate selected real fixtures and generate a reproducible review package."""
    fixtures_root = Path(fixtures_root).resolve()
    outdir = _new_output_root(outdir, fixtures_root)
    families = list(families or FAMILIES)
    if any(family not in FAMILIES for family in families) or len(set(families)) != len(families):
        raise ReviewError(f"family must be selected from {list(FAMILIES)} without duplicates")
    cases = list(cases or [])
    if any(not isinstance(case, str) or not SAFE_ID.fullmatch(case) for case in cases) or len(set(cases)) != len(cases):
        raise ReviewError("case filters must be unique safe fixture IDs")
    if fixtures_root == outdir or fixtures_root.is_relative_to(outdir):
        raise ReviewError("outdir cannot contain the read-only fixture root")
    paths = _discover(fixtures_root, families, cases)
    parsed_manifests = {path: _load_json(path) for path in paths}
    for path, manifest in parsed_manifests.items():
        _validate_manifest_shape(manifest, path)
        _validate_declared_crop_boxes(manifest, path)
        _validate_case_recipes(manifest, path)
    runtime_reporter = Reporter()
    _runtime_contracts(runtime_reporter)
    records = list(_registry.records().values())
    report = {
        "schema_version": SCHEMA_VERSION, "tool_version": VERSION,
        "generator": "skills/helix-luma/scripts/visual_review.py",
        "scope": "Integrated flagship evidence only; legacy/external catalog inventory is neither migrated nor reused.",
        "linked_path_policy": "Each linked path has path_base=fixture (resolve against source_manifest.parent) or generated (resolve against this manifest.parent). Generator links may name ../generate.py only when that real file exists.",
        "selection": {"families": families, "cases": cases},
        "runtime": {"python": sys.version.split()[0], "executable": sys.executable, "pillow": PIL.__version__,
                    "numpy": common.np.__version__, "platform": __import__("platform").platform(),
                    "luma_srgb_sha256": _sha_bytes(luma.SRGB), "littlecms_version": __import__("PIL.features", fromlist=["version"]).version("littlecms2")},
        "settings": {"output_root": ".", "fixture_root_is_read_only": True, "fail_on_existing_file": True,
                     "sheet_sampling": "integer nearest-neighbor; source pixels never hidden by fractional reduction",
                     "cpu_backend": True, "gpu_hardware_claim": False},
        "operation_contracts": records,
        "runtime_enforcement": {"valid": not runtime_reporter.failures, "checks": runtime_reporter.checks,
                                "failing_checks": runtime_reporter.failures},
        "families": [], "artifacts": [], "excluded": [],
        "visual_review": {"status": "not-performed", "direct_view_image": False, "acceptance": False,
                          "reason": "Contact-sheet generation and hash/numeric validation are not image inspection or independent QA."},
        "numerical_tolerance": "The ACTIVE runtime renders twice and compares exact float32 arrays plus stored PNG bytes. Registry cpu_tolerance documents supported cross-runtime differences; no weakened assertion is applied here.",
    }
    all_assets = []
    all_assets.extend(runtime_reporter.assets)
    for path in paths:
        manifest = parsed_manifests[path]
        # An internal non-serialized path lets the header form links on an installed copy.
        manifest["__path"] = path
        family = path.parent.parent.name
        case = path.parent.name
        reporter = Reporter()
        _audit_provenance(manifest, path, reporter)
        recipe = _audit_recipe(manifest, path, reporter)
        branches = _audit_branches(manifest, path, reporter)
        excluded_reasons = [item["detail"] for item in reporter.checks if item["status"] == "fail" and
                            item["name"] in ("origin.kind", "license.permission", "license.dedication")]
        # Permission failure is exclusion, not permission to publish a sheet.
        # Hashes/read-only diagnostics above are allowed; raster export is not.
        if excluded_reasons:
            entries = []
            reported = {"status": "excluded", "reason": excluded_reasons}
            report["excluded"].append({"family": family, "case": case, "manifest": f"{family}/{case}/manifest.json",
                                       "reason": excluded_reasons, "images_exported": False})
        else:
            entries = _adapt_evidence(manifest, path, reporter, branches, outdir, repo)
        render_report = {"status": "unavailable", "deterministic": None}
        if not excluded_reasons:
            reported = dict(render_report)
        if render and recipe is not None and not reporter.failures and not excluded_reasons:
            destination = outdir / "renders" / family / f"{case}.png"
            try:
                data, events = luma.render(recipe, path.parent, "cpu")
                repeated_data = luma.render(recipe, path.parent, "cpu")[0]
                repeat_exact = common.np.array_equal(data, repeated_data)
                reporter.check("fresh_render.repeat", repeat_exact,
                               "two independent CPU renders of this recipe have exact float32 RGBA arrays")
                fresh = luma.png_image(data)
                repeat_png = _png_reference(luma.png_image(repeated_data))
                # Match the installed Luma encoder exactly instead of comparing
                # our PNG against unrelated compression or ancillary settings.
                encoded = _png_reference(fresh)
                _write_new(destination, encoded)
                reference = path.parent / manifest["output"]
                reference_bytes = reference.read_bytes()
                exact = encoded == reference_bytes
                identical_pixels = _pixel_codes(destination) == _pixel_codes(reference)
                tolerance = _reference_tolerance(recipe, records)
                pixel_delta = _pixel_delta(destination, reference)
                reported = {"status": "pass" if exact or (tolerance is not False and pixel_delta <= tolerance) else "fail",
                            "fresh_path": _relative(destination, outdir), "fresh_sha256": _file_sha(destination),
                            "expected_reference_sha256": _file_sha(reference), "bytes_exact_with_stored_reference": exact,
                            "png_max_code_delta": pixel_delta,
                            "runtime_tolerance": tolerance if tolerance is not False else {"rtol": 0, "png_code_max": 0},
                            "within_same_runtime_reference": identical_pixels,
                            "actual_events": _stable_events(events),
                            "backend_requested": "cpu", "backend_actual": "cpu",
                            "repeatability_tolerance": "exact float32 arrays checked on the ACTIVE runtime; registry cpu_tolerance describes supported CPU differences instead",
                            "repeat_pixel_arrays_exact": repeat_exact,
                            "repeat_png_bytes_exact": repeat_png == encoded}
                if reported["status"] != "pass":
                    reporter.fail("fresh_render.reference", f"encoded max-code delta {pixel_delta}; bytes exact={exact}")
                reporter.asset(family, case, "fresh-primary-render", reported["fresh_path"],
                               {"exists": True, "sha256": reported["fresh_sha256"]})
            except Exception as exc:
                reported = {"status": "fail", "error": f"{type(exc).__name__}: {exc}", "backend_requested": "cpu"}
                reporter.fail("fresh_render.runtime", reported["error"])
        elif not render and not excluded_reasons:
            reporter.optional("fresh_render.disabled", False, "render=False explicitly requested; no fresh-render or determinism PASS is claimed")
        render_report = reported
        # Required checker and case controls have no invented expected output for
        # edited variants: links, decodability and true parameters remain explicit.
        sheet = sheet_path = None
        if not excluded_reasons:
            sheet = _sheet(entries, family, case, manifest, branches, outdir, repo)
            sheet_path = outdir / "sheets" / family / f"{case}.png"
            _write_new(sheet_path, _png_std(sheet))
            report["artifacts"].append(_artifact_link(sheet_path, outdir) | {"kind": "contact-sheet", "family": family, "case": case})
        for crop in reporter.assets:
            if crop.get("source_stage") in ("previous", "current"):
                # Keep explicit stage/position/region geometry alongside hashes.
                report["artifacts"].append(dict(crop, kind="native-crop", family=family, case=case))
        case_report = _case_report(manifest, path, family, reporter, branches, entries, sheet_path, sheet, render_report)
        if sheet_path is not None:
            case_report["new_contact_sheet"].update(_artifact_link(sheet_path, outdir))
        all_assets.extend(reporter.assets)
        report["families"].append(case_report)
    source_paths = [path for path in paths]
    report["counts"] = {"families": len({path.parent.parent.name for path in source_paths}), "cases": len(source_paths),
                        "by_family": {family: sum(path.parent.parent.name == family for path in source_paths) for family in families},
                        "linked_paths": len(all_assets), "artifacts": len(report["artifacts"]),
                        "native_crop_pngs": sum(item["kind"] == "native-crop" for item in report["artifacts"]),
                        "declared_native_crop_regions": sum(len([asset for asset in case["linked_paths"] if asset.get("stored_reference")]) // 2 for case in report["families"]),
                        "cases_valid": sum(case["valid"] for case in report["families"]),
                        "cases_complete_evidence": sum(case["complete_evidence"] for case in report["families"]),
                        "excluded": len(report["excluded"])}
    failures = list(runtime_reporter.failures)
    unavailable = []
    for case in report["families"]:
        failures.extend(f"{case['case']}: {failure}" for failure in case["failing_checks"])
        unavailable.extend(f"{case['case']}: {item}" for item in case["unavailable"])
    report.update(valid=not failures, complete_evidence=not failures and not unavailable,
                  visual_inspection_complete=False, failing_checks=failures, unavailable=unavailable)
    report["status"] = "valid-with-unavailable-evidence" if not failures and unavailable else ("valid" if not failures else "fail")
    report["manifest_link"] = {"path": "manifest.json", "relative_path": "manifest.json"}
    # Review dates/notes/digests above are copied unchanged from source manifests;
    # generated manifests intentionally contain no wall-clock timestamp or RNG.
    _write_new(outdir / "manifest.json", _json_bytes(report))
    return report


def _png_reference(image):
    import io
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", icc_profile=luma.SRGB)
    return buffer.getvalue()


def _png_std(image):
    return _png_bytes(image)


def _png_bytes(image, icc=False):
    import io
    buffer = io.BytesIO()
    extra = {"icc_profile": luma.SRGB} if icc else {}
    image.save(buffer, format="PNG", optimize=False, compress_level=9, dpi=(72, 72), **extra)
    return buffer.getvalue()


def _pixel_codes(path):
    with Image.open(path) as image:
        return list(ImageOps.exif_transpose(image).convert("RGBA").tobytes())


def _pixel_delta(first, second):
    a, b = _pixel_codes(first), _pixel_codes(second)
    return max(map(lambda pair: abs(pair[0] - pair[1]), zip(a, b)), default=0) if len(a) == len(b) else 256


def _stable_events(events):
    return [{key: value for key, value in event.items() if key not in ("cpu_ms", "gpu_ms", "total_ms", "validation_ms")}
            for event in events]


def _reference_tolerance(recipe, records):
    return False  # Same-runtime exactness is the default; never loosen byte provenance.


def build_command(parser_args):
    return build(fixtures_root=parser_args.fixtures, outdir=parser_args.outdir,
                 families=parser_args.family, cases=parser_args.case, repo=parser_args.repo, render=not parser_args.no_render)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixtures", default=str(DEFAULT_FIXTURES), help="installed examples/flagship root (read only)")
    parser.add_argument("--outdir", required=True, help="new or empty controlled output directory")
    parser.add_argument("--family", action="append", choices=FAMILIES, help="repeat to select families")
    parser.add_argument("--case", action="append", help="repeat to select real fixture IDs")
    parser.add_argument("--repo", help="optional documentation root for hybrid source links (URL bases are not generated offline)")
    parser.add_argument("--no-render", action="store_true", help="explicitly omit fresh CPU renders; reported unavailable, never passed")
    parser.add_argument("--self-test", action="store_true", help="run malformed path/parser self-tests without touching fixtures")
    args = parser.parse_args(argv)
    if args.self_test:
        try:
            _new_output_root.__name__
            for value in ("/absolute", "../escape.png", "a/../../escape.png"):
                try:
                    _safe_name(value)
                    raise AssertionError(value)
                except ReviewError:
                    pass
            args.family = None; args.cases = None; args.no_render = True; args.repo = None
            args.fixtures = str(DEFAULT_FIXTURES)
            report = build_command(args)
            assert report["settings"]["fail_on_existing_file"]
            print(json.dumps({"self_test": "pass", "unsafe_paths_rejected": 3}, sort_keys=True))
            return 0
        except Exception as exc:
            print(f"visual_review self-test: {exc}", file=sys.stderr)
            return 2
    try:
        report = build_command(args)
        print(json.dumps({"manifest": "manifest.json", "status": report["status"], "valid": report["valid"],
                          "counts": report["counts"], "failing_checks": report["failing_checks"],
                          "unavailable_count": len(report["unavailable"])}, sort_keys=True))
        return 0 if report["valid"] else 1
    except (ReviewError, OSError, ValueError) as exc:
        print(f"visual_review: {exc}", file=sys.stderr)
        return 2
    except (KeyError, TypeError, AttributeError) as exc:
        print(f"visual_review: invalid manifest structure: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
