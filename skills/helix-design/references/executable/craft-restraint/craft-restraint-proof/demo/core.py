#!/usr/bin/env python3
"""Deterministic maintenance sign, same-content structures and reduction rationale."""

from __future__ import annotations

import argparse
import copy
import hashlib
import io
import json
from pathlib import Path
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape, quoteattr

GENERATOR = "helix-craft-restraint-proof-core"
VERSION = "1.0.0"
VARIANTS = ("instruction-led", "seal-led")
LANGUAGES = ("en", "long")
SVG_NS = "http" + "://" + "www.w3.org/2000/svg"
ROLE_ORDER = (
    "site", "title", "status", "action", "condition",
    "step-1-number", "step-1", "step-2-number", "step-2", "step-3-number", "step-3",
    "contact", "avatar", "wayfinding", "disclosure",
)
ROLE_REASONS = {
    "site": "Locates the fictional workshop and bay; removing it makes the instruction ambiguous about place.",
    "title": "Names the equipment and task; removing it leaves only a generic warning.",
    "status": "Communicates the current hold once in both structures; removing it loses state, while duplicating it adds no state.",
    "action": "States the next required stop/confirmation action; it is the primary reason the direct structure exists.",
    "condition": "Preserves the explicit 0-bar opening gate rather than implying that the three steps alone are sufficient.",
    "step-1-number": "Protects ordered procedure position independently of color or spatial placement.",
    "step-1": "Retains the authored power-isolation and signal-check content.",
    "step-2-number": "Protects ordered procedure position independently of color or spatial placement.",
    "step-2": "Retains the authored valve and accessible-exit content.",
    "step-3-number": "Protects ordered procedure position independently of color or spatial placement.",
    "step-3": "Retains the authored zero-reading and record-before-guard-removal content.",
    "contact": "Identifies the fictional duty contact and channel; the name is not replaced by the avatar alone.",
    "avatar": "Provides a compact AV identity unit tied to A. Vela, with actual font-metric fit checked separately.",
    "wayfinding": "Retains the east-door/green-mark/M-2 route after the maintenance instruction.",
    "disclosure": "Prevents a fictional training composition from being mistaken for an approved real-facility isolation procedure.",
}


class ProofError(ValueError):
    """Invalid fixture, structural mutation or unsafe document geometry."""


def canonical_json(value):
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def digest_json(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def canonical_xml(raw):
    value = raw.decode("utf-8") if isinstance(raw, bytes) else raw
    return ET.canonicalize(with_comments=False, strip_text=True, rewrite_prefixes=False, from_file=io.StringIO(value)) + "\n"


def estimated_width(text, size):
    # Deliberately conservative deterministic layout estimate, not font metrics.
    widths = {" ": 0.34, "I": 0.43, "i": 0.35, "l": 0.35, "M": 0.93, "W": 1.00, "Á": 0.82, "É": 0.78, "Í": 0.45, "Ó": 0.85, "Ú": 0.80, "Ñ": 0.84}
    return sum(widths.get(char, 0.75 if char.isupper() else 0.60) for char in text) * size


def wrap_words(text, width, size):
    lines, current = [], ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if estimated_width(word, size) > width:
            raise ProofError(f"unbreakable token exceeds declared measure: {word}")
        if current and estimated_width(candidate, size) > width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines or [""]


def role_copy(fixture, language):
    if language not in LANGUAGES:
        raise ProofError(f"unknown fixture language: {language}")
    try:
        copy_data = fixture["languages"][language]["copy"]
        result = {key: copy_data[key] for key in ("site", "title", "status", "action", "condition", "contact", "avatar", "wayfinding", "disclosure")}
        if len(copy_data["steps"]) != 3:
            raise KeyError("steps")
        for index, step in enumerate(copy_data["steps"], 1):
            result[f"step-{index}-number"] = step["number"]
            result[f"step-{index}"] = step["text"]
    except (KeyError, IndexError, TypeError) as exc:
        raise ProofError(f"{language}: semantic role inventory is incomplete") from exc
    return result


def load_fixture(path):
    raw = Path(path).read_bytes()
    try:
        fixture = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ProofError(f"invalid proof fixture: {exc}") from exc
    validate_fixture(fixture)
    return fixture, raw


def validate_fixture(fixture):
    if fixture.get("schema_version") != 1 or fixture.get("fixture_version") != VERSION:
        raise ProofError("unsupported proof fixture version")
    document = fixture.get("document", {})
    if document.get("trim_px") != [24, 24, 1680, 1188] or document.get("trim_mm") != [420, 297] or document.get("bleed_px") != 24 or document.get("safe_inset_px") != 48:
        raise ProofError("proof trim/bleed/safe-area contract changed")
    if "authored" not in document.get("origin", "") or "No web translation" not in document["origin"] or "fictional" not in document["origin"]:
        raise ProofError("owned authored translation and fictional-site provenance must remain explicit")
    if set(fixture.get("languages", {})) != set(LANGUAGES):
        raise ProofError("English and supplied longest-copy Spanish fixtures are both required")
    expected_roles = None
    for language in LANGUAGES:
        data = fixture["languages"][language]
        if "authored" not in data.get("label", ""):
            raise ProofError(f"{language}: authored fixture origin is missing")
        current = role_copy(fixture, language)
        if set(current) != set(ROLE_ORDER):
            raise ProofError(f"{language}: semantic role inventory is incomplete")
        if not all(isinstance(value, str) and value.strip() for value in current.values()):
            raise ProofError(f"{language}: empty role copy")
        if current["action"] == role_copy(fixture, "en")["action"] and language == "long":
            raise ProofError("longest translation is not actually supplied")
        expected_roles = set(current) if expected_roles is None else expected_roles
        if set(current) != expected_roles:
            raise ProofError("languages changed semantic roles")
    if fixture.get("decor_seeds") != {"a": 17, "b": 29}:
        raise ProofError("decorative negative-control seeds changed")
    return fixture


def make_block(role, text, x, y, size, width, font="sans", bold=False, anchor="start", leading=None):
    lines = wrap_words(text, width, size)
    leading = leading or round(size * 1.32)
    widths = [estimated_width(line, size) for line in lines]
    widest = max(widths)
    if role not in ("action", "disclosure") and size >= 28 and any(len(line) > 88 for line in lines):
        raise ProofError(f"{role}: body line exceeds the 88-character readability guard")
    if anchor == "middle":
        left = x - widest / 2
    elif anchor == "end":
        left = x - widest
    else:
        left = x
    bbox = [round(left - 5, 3), round(y - size * 0.88 - 5, 3), round(left + widest + 5, 3), round(y + (len(lines) - 1) * leading + size * 0.28 + 5, 3)]
    return {
        "role": role, "text": text, "lines": lines, "x": x, "y": y, "size": size, "max_width": width,
        "font": font, "bold": bold, "anchor": anchor, "leading": leading,
        "line_estimated_widths": [round(value, 3) for value in widths], "deterministic_bbox": bbox,
    }


def _after(block, gap):
    return block["y"] + (len(block["lines"]) - 1) * block["leading"] + gap


def layout_blocks(fixture, language, variant):
    if variant not in VARIANTS:
        raise ProofError(f"unknown structural variant: {variant}")
    source = role_copy(fixture, language)
    blocks = {}
    if variant == "instruction-led":
        blocks["site"] = make_block("site", source["site"], 96, 106, 26, 690, font="mono", bold=True)
        blocks["title"] = make_block("title", source["title"], 96, 174, 31, 1130, bold=True)
        blocks["status"] = make_block("status", source["status"], 104, 239, 30, 430, font="mono", bold=True)
        blocks["action"] = make_block("action", source["action"], 96, 350, 64, 1420, bold=True, leading=78)
        condition_y = _after(blocks["action"], 102)
        blocks["condition"] = make_block("condition", source["condition"], 104, condition_y, 34, 1300, bold=True)
        step_x, step_y, body_width, body_size, leading, gap = 176, condition_y + 96, 1180, 28, 42, 28
    else:
        blocks["status"] = make_block("status", source["status"], 280, 305, 50, 320, bold=True, anchor="middle", leading=60)
        blocks["site"] = make_block("site", source["site"], 540, 155, 26, 420, font="mono", bold=True)
        blocks["title"] = make_block("title", source["title"], 540, 215, 31, 930, bold=True)
        blocks["action"] = make_block("action", source["action"], 540, 310, 50, 1080, bold=True, leading=62)
        condition_y = _after(blocks["action"], 88)
        blocks["condition"] = make_block("condition", source["condition"], 540, condition_y, 30, 1090, bold=True)
        step_x, step_y, body_width, body_size, leading, gap = 620, condition_y + 78, 970, 26, 38, 26
    for index in range(1, 4):
        number_role, body_role = f"step-{index}-number", f"step-{index}"
        blocks[number_role] = make_block(number_role, source[number_role], 96 if variant == "instruction-led" else 540, step_y, 28 if variant == "instruction-led" else 26, 68, font="mono", bold=True)
        blocks[body_role] = make_block(body_role, source[body_role], step_x, step_y, body_size, body_width)
        step_y = _after(blocks[body_role], leading + gap)
    blocks["contact"] = make_block("contact", source["contact"], 96, 1080, 22, 620, font="mono", bold=True)
    blocks["avatar"] = make_block("avatar", source["avatar"], 1572, 1094, 28, 58, bold=True, anchor="middle")
    blocks["wayfinding"] = make_block("wayfinding", source["wayfinding"], 96, 1120, 22, 900, leading=30)
    blocks["disclosure"] = make_block("disclosure", source["disclosure"], 1632, 104, 20, 760, anchor="end", leading=27)
    ordered = (status_first_order() if variant == "seal-led" else list(ROLE_ORDER))
    return [blocks[role] for role in ordered], ordered


def status_first_order():
    return ["status", "site", "title", "action", "condition", *ROLE_ORDER[5:]]


def contrast_ratio(foreground, background):
    def luminance(value):
        channels = [int(value[index:index + 2], 16) / 255 for index in (1, 3, 5)]
        linear = [channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4 for channel in channels]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]
    high, low = sorted((luminance(foreground), luminance(background)), reverse=True)
    return round((high + 0.05) / (low + 0.05), 3)


def color_assertions(fixture):
    palette = fixture["palette"]
    pairs = {
        "primary-ink-on-paper": (palette["ink"], palette["paper"]),
        "muted-on-paper": (palette["muted"], palette["paper"]),
        "action-on-paper": (palette["action"], palette["paper"]),
        "ink-on-signal": (palette["ink"], palette["signal"]),
        "white-on-action": (palette["white"], palette["action"]),
    }
    result = []
    for name, (foreground, background) in pairs.items():
        ratio = contrast_ratio(foreground, background)
        minimum = 4.5 if name != "primary-ink-on-paper" else 7.0
        if ratio < minimum:
            raise ProofError(f"contrast pair {name} fails {minimum}: {ratio}")
        result.append({"pair": name, "foreground": foreground, "background": background, "ratio": ratio, "required_minimum": minimum, "scope": "Deterministic sRGB contrast calculation, not a display, ink or viewing-condition measurement"})
    return result


def collision_assertions(blocks):
    safe = [72, 72, 1656, 1164]
    for block in blocks:
        bounds = block["deterministic_bbox"]
        if not (safe[0] <= bounds[0] and safe[1] <= bounds[1] and bounds[2] <= safe[2] and bounds[3] <= safe[3]):
            raise ProofError(f"{block['role']}: deterministic text bounds leave trim-safe area: {bounds}")
        if block["size"] < 20:
            raise ProofError(f"{block['role']}: text was shrunk below the 20 px native-size floor")
        for index, width in enumerate(block["line_estimated_widths"]):
            if width > block["max_width"] + 0.01:
                raise ProofError(f"{block['role']} line {index + 1} exceeds its measure")
    collisions = []
    for index, first in enumerate(blocks):
        for second in blocks[index + 1:]:
            a, b = first["deterministic_bbox"], second["deterministic_bbox"]
            if max(a[0], b[0]) < min(a[2], b[2]) and max(a[1], b[1]) < min(a[3], b[3]):
                collisions.append(f"{first['role']} vs {second['role']}")
    if collisions:
        raise ProofError(f"protected text bounds collide: {collisions}")


def attrs(items):
    return " ".join(f"{key}={quoteattr(str(value))}" for key, value in items)


def _crop_marks():
    lines = []
    for x in (24, 1704):
        for y in (24, 1212):
            horizontal_start = max(2, x - 18) if x == 24 else x + 4
            vertical_start = max(2, y - 18) if y == 24 else y + 4
            if 0 <= horizontal_start <= 1728 and 0 <= y <= 1236:
                lines.append(f'<line data-crop="horizontal" x1="{horizontal_start}" y1="{y}" x2="{horizontal_start + 14}" y2="{y}" stroke="#173C35" stroke-width="2"/>')
            if 0 <= vertical_start <= 1236 and 0 <= x <= 1728:
                lines.append(f'<line data-crop="vertical" x1="{x}" y1="{vertical_start}" x2="{x}" y2="{vertical_start + 14}" stroke="#173C35" stroke-width="2"/>')
    return lines


def _decorations(seed):
    value = seed & 0xFFFFFFFF
    lines = []
    for index in range(64):
        value = (1664525 * value + 1013904223) & 0xFFFFFFFF
        x = 3 + (value % 1722)
        value = (1664525 * value + 1013904223) & 0xFFFFFFFF
        y = (4 + value % 16) if index % 2 == 0 else (1216 + value % 16)
        radius = 1.5 + ((value >> 8) % 5)
        color = "#A94126" if index % 3 == 0 else "#173C35"
        lines.append(f'<circle data-decoration="bleed-entropy" data-decoration-index="{index}" cx="{x}" cy="{y}" r="{radius}" fill="{color}"/>')
    return lines


def render_svg(fixture, language, variant, decor_seed=None):
    blocks, reading_order = layout_blocks(fixture, language, variant)
    collision_assertions(blocks)
    if variant == "seal-led":
        status = next(block for block in blocks if block["role"] == "status")
        if max(status["line_estimated_widths"]) > 310 or len(status["lines"]) != 2:
            raise ProofError("seal status must use two lines contained by the original inner ring")
    source = role_copy(fixture, language)
    palette = fixture["palette"]
    lines = [
        '<svg xmlns="http&#x3A;//www.w3.org/2000/svg" width="1728" height="1236" viewBox="0 0 1728 1236" data-generator="helix-craft-restraint-proof-core" data-language="' + language + '" data-variant="' + variant + '" data-trim="24 24 1680 1188" data-bleed="24" data-safe-inset="48" data-reading-order="' + " ".join(reading_order) + '">',
        f"<title>{escape(source['title'])} — {escape(variant)}</title>",
        f"<desc>{escape('Fictional original training fixture. Reading order: ' + '; '.join(source[role] for role in reading_order))}</desc>",
        f'<rect id="paper" width="1728" height="1236" fill="{palette["paper"]}"/>',
        '<rect id="trim" x="24" y="24" width="1680" height="1188" fill="none" stroke="#526760" stroke-width="2"/>',
        '<rect id="safe-area" x="72" y="72" width="1584" height="1092" fill="none" stroke="none" data-safe-bounds="72 72 1656 1164"/>',
        *_crop_marks(),
    ]
    if decor_seed is not None:
        if not isinstance(decor_seed, int) or decor_seed < 0:
            raise ProofError("decorative seed must be a nonnegative integer")
        lines.extend(_decorations(decor_seed))
    # Structural regions are original geometry, not borrowed seals or product forms.
    if variant == "instruction-led":
        lines.append(f'<rect data-structure="action-first-status-chip" x="84" y="200" width="480" height="70" fill="{palette["signal"]}"/>')
        lines.append(f'<rect data-structure="action-rule" x="76" y="300" width="12" height="{max(160, _after(blocks[[b["role"] for b in blocks].index("action")], -260))}" fill="{palette["action"]}"/>')
    else:
        lines.append(f'<circle data-structure="status-first-procedural-seal" cx="280" cy="320" r="180" fill="{palette["signal"]}" stroke="{palette["ink"]}" stroke-width="8"/>')
        lines.append(f'<circle data-structure="status-first-inner-ring" cx="280" cy="320" r="153" fill="none" stroke="{palette["action"]}" stroke-width="6"/>')
        lines.append(f'<line data-structure="instruction-column-rule" x1="500" y1="194" x2="500" y2="970" stroke="{palette["action"]}" stroke-width="4"/>')
    lines.append(f'<line data-structure="footer-separation" x1="84" y1="1028" x2="1644" y2="1028" stroke="{palette["ink"]}" stroke-width="2"/>')
    lines.append(f'<rect id="avatar-unit" data-avatar-unit-px="72" x="1536" y="1044" width="72" height="72" fill="{palette["ink"]}"/>')
    for block in blocks:
        role = block["role"]
        color = palette["white"] if role == "avatar" else palette["action"] if role.endswith("-number") or role == "action" else palette["muted"] if role in ("wayfinding", "disclosure") else palette["ink"]
        font_family = "DejaVu Sans Mono" if block["font"] == "mono" else "DejaVu Sans"
        data = [
            ("x", block["x"]), ("y", block["y"]), ("font-family", font_family),
            ("font-size", block["size"]), ("font-weight", "700" if block["bold"] else "400"),
            ("fill", color), ("text-anchor", block["anchor"]), ("data-semantic-role", role),
            ("data-max-width", block["max_width"]), ("data-line-count", len(block["lines"])),
            ("data-deterministic-bbox", " ".join(str(value) for value in block["deterministic_bbox"])),
            ("data-font-source", "mono" if block["font"] == "mono" else "sans"),
        ]
        tspans = "".join(f'<tspan x="{block["x"]}" dy="{0 if index == 0 else block["leading"]}">{escape(line)}</tspan>' for index, line in enumerate(block["lines"]))
        lines.append(f'<text {attrs(data)}>{tspans}</text>')
    lines.append("</svg>")
    raw = "\n".join(lines) + "\n"
    inspect_svg(raw, fixture, language, variant, decor_seed)
    return raw


def semantic_inventory(fixture, language):
    source = role_copy(fixture, language)
    return [{"role": role, "text": source[role]} for role in ROLE_ORDER]


def build_report(fixture, fixture_bytes):
    variants = []
    for language in LANGUAGES:
        raw_by_variant = {variant: render_svg(fixture, language, variant) for variant in VARIANTS}
        inventories = []
        for variant in VARIANTS:
            blocks, order = layout_blocks(fixture, language, variant)
            raw = raw_by_variant[variant]
            variants.append({
                "language": language, "variant": variant, "reading_order": order,
                "semantic_sha256": digest_json(semantic_inventory(fixture, language)),
                "source_character_count": sum(len(item["text"]) for item in semantic_inventory(fixture, language)),
                "blocks": blocks,
                "svg_sha256": hashlib.sha256(raw.encode("utf-8")).hexdigest(),
                "normalized_xml_sha256": hashlib.sha256(canonical_xml(raw).encode("utf-8")).hexdigest(),
            })
            inventories.append(variants[-1])
        assert_same_content(fixture, language, inventories[0], inventories[1])
    decor = {}
    decor_raw = {name: render_svg(fixture, "en", "instruction-led", seed) for name, seed in fixture["decor_seeds"].items()}
    decor_semantic = [strip_decorations(raw) for raw in decor_raw.values()]
    if len(set(decor_semantic)) != 1:
        raise ProofError("decorative entropy changed semantic XML or reading order")
    if len({hashlib.sha256(raw.encode("utf-8")).hexdigest() for raw in decor_raw.values()}) != 2:
        raise ProofError("decorative seeds did not produce two visible candidates")
    for name, raw in decor_raw.items():
        root = ET.fromstring(raw)
        decor[name] = {
            "seed": fixture["decor_seeds"][name], "sha256": hashlib.sha256(raw.encode("utf-8")).hexdigest(),
            "decorative_node_count": len(root.findall(f".//{{{SVG_NS}}}circle[@data-decoration='bleed-entropy']")),
            "semantic_xml_without_decorations_sha256": hashlib.sha256(strip_decorations(raw).encode("utf-8")).hexdigest(),
            "structural_iteration": False,
        }
    report = {
        "schema_version": 1,
        "generator": GENERATOR,
        "generator_version": VERSION,
        "content_fixture_sha256": hashlib.sha256(fixture_bytes).hexdigest(),
        "fixture_provenance": fixture["document"]["origin"],
        "document": {
            "outer_px": [1728, 1236], "trim_px": [24, 24, 1680, 1188], "trim_mm": [420, 297],
            "bleed_px": 24, "safe_bounds_px": [72, 72, 1656, 1164],
            "delivery_crop": {"name": "raster-instruction-delivery.png", "crop_px": [24, 24, 1680, 1188], "resampling": "none; native-pixel trim crop"},
            "minimum_text_px": 20, "minimum_structural_stroke_px": 2,
            "bounds_model": "Conservative deterministic character factors and bounding boxes only; actual host font metrics/raster review are separate evidence.",
        },
        "iterations": [
            {"name": "seal-led-english", "language": "en", "variant": "seal-led", "information_bearing_change": "Make the original procedural hold seal the dominant first read and place the same instruction in the adjacent column.", "why_not_remove": "Keep the badge-led alternative to expose whether recognition is doing work that the actual action should do instead; it is not a decorative color control."},
            {"name": "instruction-led-english", "language": "en", "variant": "instruction-led", "information_bearing_change": "Move the stop action ahead of the procedure, demote the identical status to one chip and remove only the second visual emphasis, never the status content.", "why_not_remove": "The selected direct reading keeps action, condition and ordered steps because each has a distinct task role."},
            {"name": "seal-led-longest-translation", "language": "long", "variant": "seal-led", "information_bearing_change": "Reflow the same seal-led hierarchy with the supplied longest authored Spanish copy rather than reducing type below 20 px or dropping roles.", "why_not_remove": "Retains both status-first stress evidence and every translated role for honest comparison."},
            {"name": "instruction-led-longest-translation", "language": "long", "variant": "instruction-led", "information_bearing_change": "Extend the dominant action and procedure baselines from actual wrapped copy while preserving the 20 px floor, safe area and semantic reading order.", "why_not_remove": "Long-copy fit validates the direct mechanism rather than producing a new fixture disguised as a screenshot crop."}
        ],
        "rationale": {
            "principle": "Reduce hierarchy by changing what carries the next action, not by applying beige minimalism or deleting necessary instructions.",
            "transfer_label": "inferred hypothesis from Rams/Vitsoe principles, not a universal design law or observed Vitsoe layout",
            "reduced_decisions": [
                {"item": "second status emphasis", "decision": "removed in instruction-led", "why_not_remove_status": "One labeled status remains; duplication rather than information was removed."},
                {"item": "generic decorative identity seal", "decision": "not added to instruction-led", "why_not_remove": "The original seal survives only in the same-content alternative to test its structural influence; no borrowed seal or brand asset is used."},
                {"item": "bleed entropy", "decision": "excluded from all information iterations and trim delivery", "why_not_remove": "It is retained only as a negative control proving that visible entropy alone does not create a structural alternative."}
            ],
            "why_not_remove": [{"role": role, "reason": reason} for role, reason in ROLE_REASONS.items()],
            "same_content_requirement": "Every source role and string appears once per rendered variant in the documented reading order; only spatial/typographic hierarchy and positions differ.",
        },
        "variants": variants,
        "contrast": color_assertions(fixture),
        "decorative_negative_control": {
            "scope": "Two non-semantic bleed patterns for raster entropy only; excluded from trim delivery and never counted as an information-bearing layout iteration.",
            "variants": decor,
        },
        "limitations": ["No PDF generated or inspected", "No physical printer, trim, stock, ink, color-condition or physical-distance test", "No universal Rams-based effectiveness or maintenance-safety approval", "Deterministic bounds are not actual glyph metrics; raster inspection has a separate manifest"],
    }
    return report


def _text_content(node):
    # tspans are separately wrapped lines: reconstruct readable copy with a
    # word boundary between nodes rather than silently concatenating words.
    return " ".join(" ".join(part.split()) for part in node.itertext())


def inspect_svg(raw, fixture, language, variant, decor_seed=None):
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        raise ProofError(f"SVG parse failure: {exc}") from exc
    if root.get("data-language") != language or root.get("data-variant") != variant or root.get("data-trim") != "24 24 1680 1188":
        raise ProofError("language, variant or trim root evidence changed")
    trim = root.find(f".//{{{SVG_NS}}}rect[@id='trim']")
    if trim is None or [trim.get(key) for key in ("x", "y", "width", "height")] != ["24", "24", "1680", "1188"]:
        raise ProofError("trim rectangle changed")
    crop = root.findall(f".//{{{SVG_NS}}}line[@data-crop]")
    if len(crop) != 8 or any(float(line.get("stroke-width")) < 2 for line in crop):
        raise ProofError("eight non-faint bleed crop marks are required")
    expected_crop = []
    for markup in _crop_marks():
        node = ET.fromstring(markup)
        expected_crop.append(tuple(node.get(key) for key in ("data-crop", "x1", "y1", "x2", "y2", "stroke-width")))
    actual_crop = [tuple(node.get(key) for key in ("data-crop", "x1", "y1", "x2", "y2", "stroke-width")) for node in crop]
    if actual_crop != expected_crop:
        raise ProofError("crop-mark geometry changed")
    source = role_copy(fixture, language)
    expected_blocks, reading_order = layout_blocks(fixture, language, variant)
    expected_by_role = {block["role"]: block for block in expected_blocks}
    if root.get("data-reading-order").split() != reading_order:
        raise ProofError("documented reading order drift")
    for role in ROLE_ORDER:
        nodes = root.findall(f".//{{{SVG_NS}}}text[@data-semantic-role='{role}']")
        if len(nodes) != 1 or _text_content(nodes[0]) != " ".join(source[role].split()):
            raise ProofError(f"{role}: visible wrapped text or role fidelity changed")
        node = nodes[0]
        if float(node.get("font-size")) < 20 or len(node.findall(f"{{{SVG_NS}}}tspan")) != int(node.get("data-line-count")):
            raise ProofError(f"{role}: type floor or wrapped-line declaration drift")
        bounds = [float(value) for value in node.get("data-deterministic-bbox").split()]
        if not (72 <= bounds[0] and 72 <= bounds[1] and bounds[2] <= 1656 and bounds[3] <= 1164):
            raise ProofError(f"{role}: protected copy leaves the safe area")
        expected = expected_by_role[role]
        values = [float(node.get(key)) for key in ("x", "y", "font-size", "data-max-width")]
        target = [float(expected[key]) for key in ("x", "y", "size", "max_width")]
        if values != target or bounds != expected["deterministic_bbox"]:
            raise ProofError(f"{role}: canonical geometry differs from the generated layout")
        tspans = node.findall(f"{{{SVG_NS}}}tspan")
        if [(tspan.text or "") for tspan in tspans] != expected["lines"]:
            raise ProofError(f"{role}: canonical wrapped lines differ from the generated layout")
        for index, tspan in enumerate(tspans):
            if float(tspan.get("x")) != expected["x"] or float(tspan.get("dy")) != (0 if index == 0 else expected["leading"]):
                raise ProofError(f"{role}: baseline geometry changed")
    if variant == "seal-led":
        seal_status = root.find(f".//{{{SVG_NS}}}text[@data-semantic-role='status']")
        if seal_status.get("data-max-width") != "320" or seal_status.get("data-line-count") != "2":
            raise ProofError("seal status is not constrained to two inner-ring lines")
    decorations = root.findall(f".//{{{SVG_NS}}}circle[@data-decoration='bleed-entropy']")
    if (decor_seed is None and decorations) or (decor_seed is not None and len(decorations) != 64):
        raise ProofError("decorative entropy leaked into a semantic variant or changed count")
    if root.findall(f".//{{{SVG_NS}}}image") or root.findall(f".//{{{SVG_NS}}}foreignObject"):
        raise ProofError("external screenshot/foreign content is not original procedural geometry")
    return root


def assert_same_content(fixture, language, instruction_report, seal_report):
    if instruction_report["language"] != language or seal_report["language"] != language:
        raise ProofError("same-content comparison changed language")
    if instruction_report["semantic_sha256"] != seal_report["semantic_sha256"] or instruction_report["semantic_sha256"] != digest_json(semantic_inventory(fixture, language)):
        raise ProofError("alternative changed source semantic content")
    if instruction_report["reading_order"] == seal_report["reading_order"]:
        raise ProofError("non-structural alternative: reading order did not change")
    first_positions = {block["role"]: (block["x"], block["y"], block["size"], block["max_width"]) for block in instruction_report["blocks"]}
    second_positions = {block["role"]: (block["x"], block["y"], block["size"], block["max_width"]) for block in seal_report["blocks"]}
    changed = [role for role in ROLE_ORDER if first_positions[role] != second_positions[role]]
    if len(changed) < 8:
        raise ProofError("non-structural alternative: insufficient role-bearing hierarchy change")
    if first_positions.keys() != second_positions.keys():
        raise ProofError("alternative removed or replaced a content role")


def strip_decorations(raw):
    root = ET.fromstring(raw)
    for parent in root.iter():
        for child in list(parent):
            if child.get("data-decoration") == "bleed-entropy":
                parent.remove(child)
    return canonical_xml(ET.tostring(root, encoding="utf-8"))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, default=Path(__file__).resolve().with_name("fixture.json"))
    parser.add_argument("--variant", choices=VARIANTS, default="instruction-led")
    parser.add_argument("--language", choices=LANGUAGES, default="en")
    parser.add_argument("--decor-seed", type=int)
    parser.add_argument("--report", action="store_true")
    parser.add_argument("--normalized", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        fixture, fixture_bytes = load_fixture(args.fixture)
        if args.report:
            if args.decor_seed is not None:
                raise ProofError("a report covers the complete fixture, not one ornament")
            payload = canonical_json(build_report(fixture, fixture_bytes))
        else:
            raw = render_svg(fixture, args.language, args.variant, args.decor_seed)
            payload = canonical_xml(raw) if args.normalized else raw
        args.output.parent.mkdir(parents=True, exist_ok=True)
        temporary = args.output.with_name(args.output.name + ".tmp")
        temporary.write_text(payload, encoding="utf-8")
        temporary.replace(args.output)
    except (ProofError, OSError) as exc:
        parser.exit(2, f"craft-restraint proof error: {exc}\n")


if __name__ == "__main__":
    main()
