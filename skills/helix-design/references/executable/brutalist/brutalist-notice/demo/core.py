#!/usr/bin/env python3
"""Direct original two-ink SVG notice construction and deterministic geometry checks."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape, quoteattr

GENERATOR = "helix-brutalist-notice-core"
VERSION = "1.0.0"
VARIANTS = ("raw-stack", "neo-grid")
ROLES = {"series", "title", "state", "date", "time", "location", "admission", "instruction", "access", "practical-note"}
SVG_NS = "http" + "://" + "www.w3.org/2000/svg"
STOCK = "#f4efe5"
CARBON = "#171717"
SIGNAL = "#78232b"


class NoticeError(ValueError):
    """Reject invalid copy, unsafe geometry or a false structural comparison."""


@dataclass(frozen=True)
class Block:
    content_id: str
    role: str
    source: str
    lines: tuple
    x: float
    y: float
    width: float
    size: float
    leading: float
    region: str
    fill: str = CARBON
    family: str = "sans-serif"
    weight: str = "400"

    @property
    def top(self):
        return self.y - self.size

    @property
    def bottom(self):
        return self.y + (len(self.lines) - 1) * self.leading + self.size * 0.25

    @property
    def line_width(self):
        return max(estimated_width(line, self.size) for line in self.lines)

    @property
    def bounds(self):
        return (self.x, self.top, self.x + self.line_width, self.bottom)


def fmt(value):
    return f"{float(value):.4f}".rstrip("0").rstrip(".") or "0"


def normalized(value):
    return " ".join(value.split())


def character_factor(char):
    if char == " ":
        return 0.32
    if char in "iljI.,:;/|'!()[]":
        return 0.31
    if char in "mwMW":
        return 0.86
    if char.isupper():
        return 0.65
    if char.isdigit():
        return 0.58
    return 0.55


def estimated_width(text, size):
    return sum(character_factor(char) for char in text) * size


def wrap(source, width, size, content_id):
    lines, current = [], ""
    for word in normalized(source).split():
        if estimated_width(word, size) > width + 0.000001:
            raise NoticeError(f"{content_id}: unbreakable token exceeds measure")
        candidate = f"{current} {word}".strip()
        if current and estimated_width(candidate, size) > width + 0.000001:
            lines.append(current)
            current = word
        else:
            current = candidate
    if not current:
        raise NoticeError(f"{content_id}: source text is empty")
    lines.append(current)
    return tuple(lines)


def content_map(fixture):
    return {item["id"]: item for item in fixture["content"]}


def make_block(item, x, y, width, size, leading, region, fill=CARBON, family=None, weight=None):
    role = item["role"]
    if family is None:
        family = "monospace" if role in {"series", "state", "date", "time", "admission"} else "sans-serif"
    if weight is None:
        weight = "900" if role == "title" else "700" if role in {"series", "state", "date", "time", "admission"} else "400"
    return Block(
        item["id"], role, item["text"], wrap(item["text"], width, size, item["id"]),
        float(x), float(y), float(width), float(size), float(leading), region,
        fill, family, weight,
    )


def compose(fixture, variant):
    items = content_map(fixture)
    raw = variant == "raw-stack"
    if variant not in VARIANTS:
        raise NoticeError(f"unknown notice structure: {variant}")
    blocks = []
    if raw:
        blocks.append(make_block(items["series"], 16, 30, 208, 5, 6.5, "masthead", STOCK))
        blocks.append(make_block(items["title"], 16, 66, 208, 24, 22, "statement"))
        date_y = blocks[-1].bottom + 24
        blocks.append(make_block(items["date"], 16, date_y, 126, 7, 8.5, "date-time"))
        blocks.append(make_block(items["time"], 152, date_y, 72, 9, 10, "date-time", SIGNAL, family="monospace"))
        location_y = max(blocks[-1].bottom, blocks[-2].bottom) + 22
        blocks.append(make_block(items["location"], 16, location_y, 208, 5.5, 7, "place"))
        blocks.append(make_block(items["admission"], 16, blocks[-1].bottom + 18, 208, 6, 7.5, "admission"))
        body_y = blocks[-1].bottom + 24
        blocks.append(make_block(items["instruction"], 16, body_y, 134, 6, 8, "instruction"))
        blocks.append(make_block(items["access"], 164, body_y, 60, 4.2, 5.8, "access"))
        contact_y = max(blocks[-1].bottom, blocks[-2].bottom) + 22
        blocks.append(make_block(items["contact"], 16, contact_y, 208, 5, 6.5, "practical"))
        blocks.append(make_block(items["status"], 16, blocks[-1].bottom + 20, 208, 5.5, 7, "state", STOCK))
    else:
        blocks.append(make_block(items["series"], 16, 30, 208, 5, 6.5, "masthead", CARBON))
        blocks.append(make_block(items["title"], 16, 66, 126, 17, 16, "statement"))
        blocks.append(make_block(items["date"], 158, 62, 62, 6, 7.5, "date-time", CARBON))
        time_y = blocks[-1].bottom + 20
        blocks.append(make_block(items["time"], 158, time_y, 66, 9, 10, "date-time", STOCK, family="monospace"))
        location_y = max(132, blocks[1].bottom + 22, blocks[-1].bottom + 24)
        blocks.append(make_block(items["location"], 16, location_y, 126, 5.2, 6.8, "place"))
        blocks.append(make_block(items["admission"], 158, location_y, 66, 5, 6.5, "admission"))
        body_y = max(blocks[-1].bottom, blocks[-2].bottom) + 24
        blocks.append(make_block(items["instruction"], 16, body_y, 208, 5.5, 7.2, "instruction"))
        practical_y = blocks[-1].bottom + 22
        blocks.append(make_block(items["access"], 16, practical_y, 126, 4.5, 6, "access"))
        blocks.append(make_block(items["contact"], 158, practical_y, 66, 4.5, 6, "practical"))
        status_y = max(blocks[-1].bottom, blocks[-2].bottom) + 22
        blocks.append(make_block(items["status"], 16, status_y, 208, 5.5, 7, "state", STOCK))
    layout = tuple(blocks)
    assert_layout(layout, fixture, variant)
    return layout


def assert_layout(blocks, fixture, variant):
    items = content_map(fixture)
    identifiers = [block.content_id for block in blocks]
    if len(identifiers) != len(set(identifiers)) or set(identifiers) != set(items):
        raise NoticeError("layout changed, dropped or duplicated content membership")
    for block in blocks:
        if block.role != items[block.content_id]["role"]:
            raise NoticeError(f"{block.content_id}: role fidelity failed")
        if normalized(" ".join(block.lines)) != normalized(block.source):
            raise NoticeError(f"{block.content_id}: wrapped copy differs from source")
        left, top, right, bottom = block.bounds
        if left < 16 - 0.001 or top < 16 - 0.001 or right > 224 + 0.001 or bottom > 324 + 0.001:
            raise NoticeError(f"{block.content_id}: text leaves safe trim: {block.bounds}")
        if block.line_width > block.width + 0.001:
            raise NoticeError(f"{block.content_id}: estimated line width exceeds measure")
    for index, first in enumerate(blocks):
        for second in blocks[index + 1:]:
            a, b = first.bounds, second.bounds
            if a[0] < b[2] - 0.001 and a[2] > b[0] + 0.001 and a[1] < b[3] - 0.001 and a[3] > b[1] + 0.001:
                raise NoticeError(f"text collision: {first.content_id} and {second.content_id}")
    title = next(block for block in blocks if block.content_id == "title")
    paragraph = next(block for block in blocks if block.content_id == "instruction")
    stress = fixture["stress_case"]
    if len(title.lines) < stress["minimum_title_lines"] or len(paragraph.lines) < stress["minimum_paragraph_lines"]:
        raise NoticeError("notice no longer stresses title and paragraph wrapping")
    if len(paragraph.source) < stress["minimum_paragraph_characters"]:
        raise NoticeError("instruction stress copy is no longer long enough")


def linear_channel(value):
    channel = value / 255
    return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4


def luminance(hex_color):
    if not re.fullmatch(r"#[0-9a-f]{6}", hex_color):
        raise NoticeError(f"invalid color: {hex_color}")
    red, green, blue = (int(hex_color[index:index + 2], 16) for index in (1, 3, 5))
    return 0.2126 * linear_channel(red) + 0.7152 * linear_channel(green) + 0.0722 * linear_channel(blue)


def contrast(first, second):
    high, low = sorted((luminance(first), luminance(second)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def attrs(items):
    return " ".join(f"{key}={quoteattr(str(value))}" for key, value in items)


def render_svg(fixture, variant):
    blocks = compose(fixture, variant)
    status = next(block for block in blocks if block.content_id == "status")
    state_top = fmt(status.top - 8)
    state_height = fmt(status.bottom - status.top + 16)
    items = content_map(fixture)
    if variant == "neo-grid":
        title = next(block for block in blocks if block.content_id == "title")
        date = next(block for block in blocks if block.content_id == "date")
        time = next(block for block in blocks if block.content_id == "time")
        admission = next(block for block in blocks if block.content_id == "admission")
        statement_top = fmt(title.top - 8)
        statement_height = fmt(title.bottom - title.top + 16)
        datetime_top = fmt(min(date.top, time.top) - 12)
        datetime_bottom = max(date.bottom, time.bottom) + 8
        datetime_height = fmt(datetime_bottom - float(datetime_top))
        time_top = fmt(time.top - 4)
        time_height = fmt(time.bottom - time.top + 8)
        admission_top = fmt(admission.top - 8)
        admission_height = fmt(admission.bottom - admission.top + 16)
    description = " | ".join(f"{item['role']}: {item['text']}" for item in fixture["content"])
    lines = [
        '<svg xmlns="http&#x3A;//www.w3.org/2000/svg" width="240mm" height="340mm" viewBox="0 0 240 340" data-generator="' + GENERATOR + '" data-generator-version="' + VERSION + '" data-variant="' + variant + '" data-notice-state="' + fixture["notice_state"] + '" data-ink-count="2">',
        '<title>Open Print Table / Session 03 — Make a mark. Leave a page.</title>',
        f'<desc>{escape(description)}</desc>',
        f'<rect id="trim" data-trim="240x340mm" x="0" y="0" width="240" height="340" fill="{STOCK}"/>',
        f'<rect id="safe-area" data-safe-area="16,16,224,324" x="16" y="16" width="208" height="308" fill="none" stroke="{CARBON}" stroke-width="0.25"/>',
        '<g id="crop-marks" data-trim-state="exposed-inside-cut-boundary" fill="none" stroke="#171717" stroke-width="0.45">',
        '<line x1="4" y1="4" x2="12" y2="12"/><line x1="4" y1="12" x2="12" y2="4"/>',
        '<line x1="228" y1="4" x2="236" y2="12"/><line x1="228" y1="12" x2="236" y2="4"/>',
        '<line x1="4" y1="328" x2="12" y2="336"/><line x1="4" y1="336" x2="12" y2="328"/>',
        '<line x1="228" y1="328" x2="236" y2="336"/><line x1="228" y1="336" x2="236" y2="328"/>',
        '</g>',
        f'<g id="direct-construction" data-structure="{variant}" data-palette="carbon-signal-on-unprinted-stock">',
    ]
    if variant == "raw-stack":
        lines.extend([
            f'<rect data-band-for="masthead" x="16" y="16" width="208" height="24" fill="{SIGNAL}"/>',
            f'<rect data-band-for="date-time" x="16" y="102" width="208" height="2" fill="{CARBON}"/>',
            f'<rect data-band-for="admission" x="16" y="164" width="208" height="2" fill="{SIGNAL}"/>',
            f'<rect data-band-for="state" x="12" y="{state_top}" width="216" height="{state_height}" fill="{SIGNAL}"/>',
            f'<rect data-band-for="state-edge" x="12" y="{state_top}" width="4" height="{state_height}" fill="{CARBON}"/>',
        ])
    else:
        lines.extend([
            f'<rect data-cell-for="statement" x="12" y="{statement_top}" width="138" height="{statement_height}" fill="none" stroke="{CARBON}" stroke-width="2.4"/>',
            f'<rect data-cell-for="date-time-underlay" data-purpose="one-displaced-date-group-keyline" x="154" y="{fmt(float(datetime_top) + 4)}" width="74" height="{datetime_height}" fill="none" stroke="{SIGNAL}" stroke-width="2"/>',
            f'<rect data-cell-for="date-time" x="150" y="{datetime_top}" width="74" height="{datetime_height}" fill="none" stroke="{CARBON}" stroke-width="2.4"/>',
            f'<rect data-cell-for="time" x="154" y="{time_top}" width="74" height="{time_height}" fill="{SIGNAL}"/>',
            f'<rect data-cell-for="admission" x="150" y="{admission_top}" width="74" height="{admission_height}" fill="none" stroke="{CARBON}" stroke-width="2.4"/>',
            f'<rect data-cell-for="state" x="12" y="{state_top}" width="216" height="{state_height}" fill="{SIGNAL}"/>',
        ])
    for block in blocks:
        lines.append(f'<g data-region="{block.region}" data-content-id="{block.content_id}">')
        text_attrs = [
            ("x", fmt(block.x)), ("y", fmt(block.y)), ("data-role", block.role),
            ("data-content-id", block.content_id), ("data-max-width", fmt(block.width)),
            ("data-leading", fmt(block.leading)), ("data-region", block.region),
            ("font-family", block.family), ("font-size", fmt(block.size)),
            ("font-weight", block.weight), ("fill", block.fill), ("aria-label", block.source),
        ]
        lines.append("<text " + attrs(text_attrs) + ">")
        for index, line in enumerate(block.lines):
            lines.append(f'<tspan data-line="{index + 1}" x="{fmt(block.x)}" y="{fmt(block.y + index * block.leading)}">{escape(line)}</tspan>')
        lines.extend(['</text>', '</g>'])
    lines.extend([
        '</g>',
        f'<g id="production-labels" data-purpose="expose-physical-state" font-family="monospace" font-size="2.8" fill="{CARBON}">',
        '<text x="16" y="11">TRIM 240×340 / SAFE 16 / ORIGINAL CONSTRUCTION</text>',
        '<text x="224" y="11" text-anchor="end">TWO INKS / CARBON + SIGNAL / NO IMAGE</text>',
        '<text x="16" y="332">OPEN PRINT TABLE / 03 / CONFIRMED / SOURCE COPY PRESERVED IN BOTH STRUCTURES</text>',
        '</g>',
        '</svg>',
        '',
    ])
    return "\n".join(lines)


def local_name(name):
    return name.split("}", 1)[-1]


def canonical_xml(xml_bytes):
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as exc:
        raise NoticeError(f"invalid SVG: {exc}") from exc

    def emit(node, depth=0):
        attr = sorted((local_name(key), value) for key, value in node.attrib.items())
        if node is root:
            attr.append(("xmlns", SVG_NS))
            attr.sort()
        start = "  " * depth + "<" + local_name(node.tag)
        if attr:
            start += " " + attrs(attr)
        children = list(node)
        text = (node.text or "").strip()
        if not children:
            return [start + (f">{escape(text)}</{local_name(node.tag)}>" if text else "/>" )]
        output = [start + ">"]
        if text:
            output.append("  " * (depth + 1) + escape(text))
        for child in children:
            output.extend(emit(child, depth + 1))
        output.append("  " * depth + f"</{local_name(node.tag)}>")
        return output
    return "\n".join(emit(root)) + "\n"


def blocks_from_xml(root, fixture):
    items = content_map(fixture)
    output = []
    for node in root.findall(f".//{{{SVG_NS}}}text[@data-content-id]"):
        content_id = node.get("data-content-id")
        item = items[content_id]
        children = [child for child in node if local_name(child.tag) == "tspan"]
        lines = tuple(normalized("".join(child.itertext())) for child in children)
        if not lines or normalized(" ".join(lines)) != normalized(item["text"]):
            raise NoticeError(f"{content_id}: visible source text changed")
        if node.get("aria-label") != item["text"] or node.get("data-role") != item["role"]:
            raise NoticeError(f"{content_id}: accessible copy or role changed")
        block = Block(
            content_id, item["role"], item["text"], lines,
            float(node.get("x")), float(node.get("y")), float(node.get("data-max-width")),
            float(node.get("font-size")), float(node.get("data-leading")), node.get("data-region"),
            node.get("fill"), node.get("font-family"), node.get("font-weight"),
        )
        for index, child in enumerate(children):
            if float(child.get("x")) != block.x or float(child.get("y")) != block.y + index * block.leading:
                raise NoticeError(f"{content_id}: baseline drift")
        output.append(block)
    return tuple(output)


def inspect_svg(xml_or_root, fixture, variant):
    root = ET.fromstring(xml_or_root) if not isinstance(xml_or_root, ET.Element) else xml_or_root
    if local_name(root.tag) != "svg" or root.get("data-variant") != variant:
        raise NoticeError("notice variant identity missing")
    if (root.get("width"), root.get("height"), root.get("viewBox")) != ("240mm", "340mm", "0 0 240 340"):
        raise NoticeError("notice trim or viewBox changed")
    if root.get("data-notice-state") != "confirmed" or root.get("data-ink-count") != "2":
        raise NoticeError("notice state or two-ink declaration changed")
    for node in root.iter():
        if local_name(node.tag) in {"image", "foreignObject", "script"} or any(local_name(key) in {"href", "src"} for key in node.attrib):
            raise NoticeError("external image/script structure is forbidden")
        if local_name(node.tag) == "rect":
            x, y = float(node.get("x", 0)), float(node.get("y", 0))
            right, bottom = x + float(node.get("width")), y + float(node.get("height"))
            if x < 0 or y < 0 or right > 240.000001 or bottom > 340.000001:
                raise NoticeError("rectangle exceeds the exposed trim")
        if local_name(node.tag) == "line" and any(float(node.get(axis)) < 0 for axis in ("x1", "y1", "x2", "y2")):
            raise NoticeError("line exceeds the exposed trim")
        for key in ("fill", "stroke"):
            value = node.get(key)
            if value and value not in {STOCK, CARBON, SIGNAL, "none"}:
                raise NoticeError(f"unapproved ink or decoration: {value}")
    assert len(root.findall(f".//{{{SVG_NS}}}g[@data-region]")) == 10
    status_node = root.find(f".//{{{SVG_NS}}}text[@data-content-id='status']")
    status_rect = root.find(f".//{{{SVG_NS}}}rect[@data-band-for='state']")
    if status_rect is None:
        status_rect = root.find(f".//{{{SVG_NS}}}rect[@data-cell-for='state']")
    if status_node is None or status_rect is None or status_node.get("fill") != STOCK or status_rect.get("fill") != SIGNAL:
        raise NoticeError("visible confirmed state must pair stock-colored text with its signal-ink band")
    rect_top = float(status_rect.get("y"))
    rect_bottom = rect_top + float(status_rect.get("height"))
    text_top = float(status_node.get("y")) - float(status_node.get("font-size"))
    text_bottom = float(status_node.get("y")) + (len(status_node) - 1) * float(status_node.get("data-leading")) + float(status_node.get("font-size")) * 0.25
    if text_top < rect_top or text_bottom > rect_bottom:
        raise NoticeError("state text escaped its contrast-providing ink band")
    if variant == "neo-grid":
        time_node = root.find(f".//{{{SVG_NS}}}text[@data-content-id='time']")
        time_rect = root.find(f".//{{{SVG_NS}}}rect[@data-cell-for='time']")
        if time_node is None or time_rect is None or time_node.get("fill") != STOCK or time_rect.get("fill") != SIGNAL:
            raise NoticeError("neo-grid must pair visible time text with signal ink")
        time_top = float(time_node.get("y")) - float(time_node.get("font-size"))
        time_bottom = float(time_node.get("y")) + float(time_node.get("font-size")) * 0.25
        band_top = float(time_rect.get("y"))
        band_bottom = band_top + float(time_rect.get("height"))
        if time_top < band_top or time_bottom > band_bottom:
            raise NoticeError("time text escaped its contrast-providing ink band")
        admission_rect = root.find(f".//{{{SVG_NS}}}rect[@data-cell-for='admission']")
        instruction_node = root.find(f".//{{{SVG_NS}}}text[@data-content-id='instruction']")
        admission_bottom = float(admission_rect.get("y")) + float(admission_rect.get("height"))
        instruction_top = float(instruction_node.get("y")) - float(instruction_node.get("font-size"))
        if admission_bottom + 2.4 >= instruction_top:
            raise NoticeError("admission frame collides with instruction copy")
    blocks = blocks_from_xml(root, fixture)
    assert_layout(blocks, fixture, variant)
    if len(blocks) != 10:
        raise NoticeError("notice lost content roles")
    if variant == "raw-stack":
        title = next(block for block in blocks if block.content_id == "title")
        instruction = next(block for block in blocks if block.content_id == "instruction")
        if title.width != 208 or instruction.width != 134:
            raise NoticeError("raw-stack must keep its direct full-title and split instruction measures")
    else:
        title = next(block for block in blocks if block.content_id == "title")
        instruction = next(block for block in blocks if block.content_id == "instruction")
        if title.width != 126 or instruction.width != 208 or title.region != "statement":
            raise NoticeError("neo-grid must use framed title cells and a full instruction measure")
        if not root.findall(f".//{{{SVG_NS}}}rect[@data-cell-for]"):
            raise NoticeError("neo-grid lost its structural cells")
    return {"root": root, "blocks": blocks, "variant": variant}


def structural_signature(inspected):
    return tuple((block.content_id, block.x, block.y, block.width, block.lines, block.region) for block in inspected["blocks"])


def assert_structural_alternatives(primary, alternative):
    if primary["variant"] == alternative["variant"]:
        raise NoticeError("non-structural alternative reused the same layout identity")
    if [(block.content_id, block.source, block.role) for block in primary["blocks"]] != [(block.content_id, block.source, block.role) for block in alternative["blocks"]]:
        raise NoticeError("notice alternatives changed copy or roles")
    if structural_signature(primary) == structural_signature(alternative):
        raise NoticeError("non-structural color-only or decoration-only alternative")


def geometry_report(fixture, fixture_bytes):
    raws = {variant: render_svg(fixture, variant) for variant in VARIANTS}
    inspected = {variant: inspect_svg(raws[variant], fixture, variant) for variant in VARIANTS}
    assert_structural_alternatives(inspected["raw-stack"], inspected["neo-grid"])
    variants = {}
    for variant, package in inspected.items():
        variants[variant] = {
            "roles": {block.content_id: block.role for block in package["blocks"]},
            "lines": {block.content_id: list(block.lines) for block in package["blocks"]},
            "line_width_estimates": {block.content_id: [fmt(estimated_width(line, block.size)) for line in block.lines] for block in package["blocks"]},
            "bounds": {block.content_id: [fmt(value) for value in block.bounds] for block in package["blocks"]},
            "measures": {block.content_id: fmt(block.width) for block in package["blocks"]},
            "regions": {block.content_id: block.region for block in package["blocks"]},
        }
    return {
        "schema_version": 1,
        "generator": GENERATOR,
        "generator_version": VERSION,
        "content_fixture_sha256": hashlib.sha256(fixture_bytes).hexdigest(),
        "semantic_content_sha256": digest_json(fixture["content"]),
        "document": fixture["document"],
        "notice_state": fixture["notice_state"],
        "palette": {
            **fixture["palette"],
            "ink_count": 2,
            "carbon_on_stock_contrast": round(contrast(CARBON, STOCK), 4),
            "signal_on_stock_contrast": round(contrast(SIGNAL, STOCK), 4),
            "stock_on_signal_contrast": round(contrast(STOCK, SIGNAL), 4),
            "scope": "Deterministic sRGB contrast calculations for declared pairs; not a complete accessibility or viewing-condition result.",
        },
        "same_content": True,
        "variants": variants,
        "raster_note": "Raster captures and direct visual inspection are separate from this normalized geometry report. Physical print and PDF remain uncommissioned.",
    }


def digest_json(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def canonical_json(value):
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def read_fixture(path):
    raw = Path(path).read_bytes()
    try:
        fixture = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise NoticeError(f"invalid fixture JSON: {exc}") from exc
    return validate_fixture(fixture), raw


def validate_fixture(fixture):
    if fixture.get("schema_version") != 1 or fixture.get("fixture_version") != "1.0.0" or fixture.get("notice_state") != "confirmed":
        raise NoticeError("unsupported fixture or notice state")
    if fixture.get("document") != {
        "trim_width": 240, "trim_height": 340, "unit": "mm", "safe_left": 16, "safe_top": 16,
        "safe_right": 224, "safe_bottom": 324,
        "cropping": "Trim marks are exposed inside the 240 by 340 mm cut boundary; there is no external bleed or hidden oversized artboard.",
    }:
        raise NoticeError("fixture trim, safe area or exposed crop description changed")
    if fixture.get("palette") != {"stock": STOCK, "carbon_ink": CARBON, "signal_ink": SIGNAL}:
        raise NoticeError("fixture two-ink palette changed")
    content = fixture.get("content", [])
    if len(content) != 10 or [item["id"] for item in content] != ["series", "title", "status", "date", "time", "location", "admission", "instruction", "access", "contact"]:
        raise NoticeError("fixture must retain all ten named information records")
    for item in content:
        if set(item) != {"id", "role", "text"} or item["role"] not in ROLES or not isinstance(item["text"], str) or not normalized(item["text"]):
            raise NoticeError("invalid notice content role or source text")
    stress = fixture.get("stress_case", {})
    instruction = content_map(fixture)["instruction"]["text"]
    if stress.get("minimum_paragraph_characters", 0) < 150 or len(instruction) < stress["minimum_paragraph_characters"]:
        raise NoticeError("long-copy stress requirement was weakened or is unmet")
    if contrast(CARBON, STOCK) < 7 or contrast(SIGNAL, STOCK) < 4.5:
        raise NoticeError("declared ink pairs no longer meet the package contrast guards")
    return fixture


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, default=Path(__file__).with_name("fixture.json"))
    parser.add_argument("--variant", choices=VARIANTS, default="raw-stack")
    parser.add_argument("--normalized", action="store_true")
    parser.add_argument("--report", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    try:
        fixture, raw = read_fixture(args.fixture)
        if args.report:
            if args.normalized:
                raise NoticeError("--report cannot be combined with --normalized")
            output = canonical_json(geometry_report(fixture, raw))
        else:
            svg = render_svg(fixture, args.variant)
            inspect_svg(svg, fixture, args.variant)
            output = canonical_xml(svg.encode("utf-8")) if args.normalized else svg
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(output, encoding="utf-8")
        else:
            print(output, end="")
    except (NoticeError, OSError) as exc:
        parser.exit(2, f"notice construction rejected input: {exc}\n")


if __name__ == "__main__":
    main()
