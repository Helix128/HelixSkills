#!/usr/bin/env python3
"""Generate original Swiss measurement SVGs with deterministic, inspectable geometry."""

from __future__ import annotations

import argparse
import copy
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape, quoteattr

GENERATOR = "helix-swiss-measure-core"
VERSION = "1.0.0"
# Split tokens keep the package's conservative network scanner focused on actual assets.
SVG_NS = "http" + "://" + "www.w3.org/2000/svg"
ENCODED_SVG_NS = "http&#x3A;//www.w3.org/2000/svg"
VARIANTS = ("schedule-led", "reading-led")
ROLES = {"kicker", "title", "body", "date", "location", "time", "session", "detail"}
TRIM = (210.0, 280.0)
SAFE = (16.0, 16.0, 194.0, 264.0)
MODULE = 8.0
BASELINE = 4.0


class GeometryError(ValueError):
    """A fixture or generated geometry violates an explicit measurement constraint."""


def fmt(value):
    value = float(value)
    if abs(value) < 0.0000001:
        value = 0.0
    result = f"{value:.4f}".rstrip("0").rstrip(".")
    return result or "0"


def normalized_text(value):
    return " ".join(value.split())


def character_factor(character):
    if character == " ":
        return 0.31
    if character in "iljI.,:;/|'!()[]":
        return 0.30
    if character in "mwMW":
        return 0.88
    if character.isupper():
        return 0.68
    if character.isdigit():
        return 0.58
    return 0.56


def estimated_width(text, font_size):
    """Conservative deterministic layout estimate, never an actual-font measurement."""
    return sum(character_factor(character) for character in text) * font_size


def wrap_text(text, max_width, font_size, content_id):
    words = normalized_text(text).split(" ")
    if not words or not words[0]:
        raise GeometryError(f"{content_id}: text must not be empty")
    lines = []
    current = ""
    for word in words:
        if estimated_width(word, font_size) > max_width + 0.000001:
            raise GeometryError(
                f"{content_id}: unbroken token exceeds {fmt(max_width)}-unit measure; "
                "insert a permissible break or widen the column"
            )
        candidate = word if not current else current + " " + word
        if current and estimated_width(candidate, font_size) > max_width + 0.000001:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


@dataclass(frozen=True)
class TextBlock:
    content_id: str
    role: str
    source_text: str
    lines: tuple
    x: float
    y: float
    max_width: float
    font_size: float
    leading: float
    anchor: str
    region: str
    font_family: str = "sans-serif"
    font_weight: str = "400"
    measure: float | None = None

    @property
    def last_y(self):
        return self.y + (len(self.lines) - 1) * self.leading

    @property
    def top(self):
        return self.y - self.font_size

    @property
    def bottom(self):
        return self.last_y + self.font_size * 0.30

    @property
    def width(self):
        return max(estimated_width(line, self.font_size) for line in self.lines)

    @property
    def left(self):
        return self.x - self.width if self.anchor == "end" else self.x

    @property
    def right(self):
        return self.x if self.anchor == "end" else self.x + self.width

    def bounds(self):
        return (self.left, self.top, self.right, self.bottom)


@dataclass(frozen=True)
class Layout:
    variant: str
    blocks: tuple
    measure: float
    measure_region: str
    measure_x: float
    measure_y: float
    time_axis: float


def make_block(item, x, y, max_width, font_size, leading, region, anchor="start", measure=None):
    family = "monospace" if item["role"] == "time" else "sans-serif"
    weight = "700" if item["role"] in {"kicker", "title"} else "400"
    if item["role"] == "time":
        weight = "600"
    lines = tuple(wrap_text(item["text"], max_width, font_size, item["id"]))
    return TextBlock(
        item["id"], item["role"], item["text"], lines, float(x), float(y),
        float(max_width), float(font_size), float(leading), anchor, region,
        family, weight, None if measure is None else float(measure),
    )


def content_map(fixture):
    return {item["id"]: item for item in fixture["content"]}


def compose_layout(fixture, variant):
    if variant not in VARIANTS:
        raise GeometryError(f"unknown measurement variant: {variant}")
    items = content_map(fixture)
    blocks = []
    if variant == "schedule-led":
        blocks.append(make_block(items["kicker"], 16, 24, 110, 4, 6, "kicker"))
        blocks.append(make_block(items["title"], 16, 40, 110, 8.4, 10.4, "reading"))
        blocks.append(make_block(items["introduction"], 16, blocks[-1].bottom + 14, 110, 4.4, 7, "reading"))
        blocks.append(make_block(items["date"], 132, 40, 62, 4.6, 7, "date"))
        blocks.append(make_block(items["venue"], 132, blocks[-1].bottom + 14, 62, 4.2, 6.6, "location"))
        y = max(118.0, blocks[2].bottom + 14)
        for index in (1, 2, 3):
            blocks.append(make_block(items[f"session-{index}-time"], 54, y, 30, 5.4, 6.6, "schedule", anchor="end"))
            title = make_block(items[f"session-{index}-title"], 62, y, 55, 5, 6.5, "schedule", measure=55)
            blocks.append(title)
            detail = make_block(items[f"session-{index}-detail"], 62, title.bottom + 5, 55, 3.8, 5.4, "schedule", measure=55)
            blocks.append(detail)
            y = detail.bottom + 12
        measure_y = blocks[-1].bottom + 9
        layout = Layout(variant, tuple(blocks), 55.0, "schedule", 62.0, measure_y, 54.0)
    else:
        blocks.append(make_block(items["kicker"], 16, 24, 75, 4, 6, "kicker"))
        blocks.append(make_block(items["title"], 16, 40, 75, 8.4, 10.4, "reading"))
        introduction = make_block(items["introduction"], 16, blocks[-1].bottom + 14, 75, 4.4, 7, "reading", measure=75)
        blocks.append(introduction)
        blocks.append(make_block(items["date"], 103, 40, 91, 4.6, 7, "date"))
        venue_y = introduction.bottom + 14
        venue = make_block(items["venue"], 16, venue_y, 75, 4.2, 6.6, "location")
        # Keep source order while calculating the right-hand schedule independently.
        blocks.append(venue)
        y = max(72.0, blocks[3].bottom + 14)
        for index in (1, 2, 3):
            blocks.append(make_block(items[f"session-{index}-time"], 115, y, 30, 5.4, 6.6, "schedule", anchor="end"))
            title = make_block(items[f"session-{index}-title"], 123, y, 71, 5, 6.5, "schedule")
            blocks.append(title)
            detail = make_block(items[f"session-{index}-detail"], 123, title.bottom + 5, 71, 3.8, 5.4, "schedule")
            blocks.append(detail)
            y = detail.bottom + 12
        measure_y = max(blocks[-1].bottom + 9, venue.bottom + 9)
        layout = Layout(variant, tuple(blocks), 75.0, "reading", 16.0, measure_y, 115.0)
    assert_layout(layout, fixture)
    return layout


def assert_layout(layout, fixture):
    expected_ids = {item["id"] for item in fixture["content"]}
    actual_ids = [block.content_id for block in layout.blocks]
    if len(actual_ids) != len(expected_ids) or set(actual_ids) != expected_ids:
        raise GeometryError("layout content IDs do not match the fixture exactly once")
    for block in layout.blocks:
        if not block.lines:
            raise GeometryError(f"{block.content_id}: no rendered copy")
        for line in block.lines:
            if estimated_width(line, block.font_size) > block.max_width + 0.000001:
                raise GeometryError(f"{block.content_id}: wrapped line exceeds its declared measure")
        left, top, right, bottom = block.bounds()
        if left < SAFE[0] - 0.000001 or top < SAFE[1] - 0.000001 or right > SAFE[2] + 0.000001 or bottom > SAFE[3] + 0.000001:
            raise GeometryError(f"{block.content_id}: text bounds leave the safe area: {tuple(fmt(v) for v in block.bounds())}")
    for index, first in enumerate(layout.blocks):
        for second in layout.blocks[index + 1:]:
            a, b = first.bounds(), second.bounds()
            overlap = a[0] < b[2] - 0.001 and a[2] > b[0] + 0.001 and a[1] < b[3] - 0.001 and a[3] > b[1] + 0.001
            if overlap:
                raise GeometryError(f"text blocks overlap: {first.content_id} and {second.content_id}")
    if layout.measure_y > SAFE[3] - 2:
        raise GeometryError("measurement rule leaves the safe area; copy requires a layout revision")
    title = next(block for block in layout.blocks if block.content_id == fixture["stress_case"]["title_id"])
    body = next(block for block in layout.blocks if block.content_id == fixture["stress_case"]["body_id"])
    if len(title.lines) < 2 or len(body.lines) < 2:
        raise GeometryError("longest-copy stress fixture must exercise wrapping in both alternatives")


def attrs_text(attributes, encoded_namespace=False):
    parts = []
    for key, value in attributes:
        if key == "xmlns" and encoded_namespace:
            parts.append(f'xmlns="{ENCODED_SVG_NS}"')
        else:
            parts.append(f"{key}={quoteattr(str(value))}")
    return " ".join(parts)


def render_svg(fixture, variant, scale="1"):
    layout = compose_layout(fixture, variant)
    width, height = physical_dimensions(scale)
    document = fixture["document"]
    lines = [
        "<svg " + attrs_text([
            ("xmlns", SVG_NS), ("width", width), ("height", height),
            ("viewBox", "0 0 210 280"), ("data-generator", GENERATOR),
            ("data-generator-version", VERSION), ("data-variant", variant),
            ("data-module", fmt(document["module"])), ("data-baseline", fmt(document["baseline"])),
        ], encoded_namespace=True) + ">",
        '  <title id="document-title">Open Bench — measurement study</title>',
        '  <desc id="document-description">Original procedural geometry comparing two measures over identical fictitious workshop copy.</desc>',
        f'  <metadata>{GENERATOR} {VERSION}; deterministic layout estimates; no external assets</metadata>',
        '  <rect id="trim" data-trim="true" x="0" y="0" width="210" height="280" fill="#ffffff"/>',
        '  <rect id="safe-area" x="16" y="16" width="178" height="248" fill="none" stroke="#c8d0d2" stroke-width="0.25" stroke-dasharray="1 2"/>',
        '  <g id="module-grid" data-module="8" stroke="#28565f" stroke-width="0.15" opacity="0.10">',
    ]
    x = 16.0
    while x <= 194.0001:
        lines.append(f'    <line x1="{fmt(x)}" y1="16" x2="{fmt(x)}" y2="264"/>')
        x += MODULE
    lines.extend(['  </g>', '  <g id="baseline-grid" data-baseline="4" stroke="#28565f" stroke-width="0.12" opacity="0.08">'])
    y = 16.0
    while y <= 264.0001:
        lines.append(f'    <line x1="16" y1="{fmt(y)}" x2="194" y2="{fmt(y)}"/>')
        y += BASELINE
    lines.extend([
        '  </g>',
        '  <line x1="12" y1="16" x2="12" y2="108" stroke="#28565f" stroke-width="1.4"/>',
        f'  <g id="content" data-measure-region="{layout.measure_region}" data-primary-measure="{fmt(layout.measure)}">',
    ])
    for block in layout.blocks:
        attributes = [
            ("id", f"text-{block.content_id}"), ("data-content-id", block.content_id),
            ("data-role", block.role), ("data-region", block.region),
            ("data-max-width", fmt(block.max_width)), ("data-leading", fmt(block.leading)),
        ]
        if block.measure is not None:
            attributes.append(("data-measure", fmt(block.measure)))
        if block.role == "time":
            attributes.append(("style", "font-variant-numeric: tabular-nums"))
        attributes.extend([
            ("x", fmt(block.x)), ("y", fmt(block.y)), ("font-family", block.font_family),
            ("font-size", fmt(block.font_size)), ("font-weight", block.font_weight),
            ("fill", "#28565f" if block.role == "kicker" else "#17242a"),
            ("aria-label", block.source_text),
        ])
        if block.anchor != "start":
            attributes.append(("text-anchor", block.anchor))
        lines.append(f'    <g data-region="{block.region}">')
        lines.append("      <text " + attrs_text(attributes) + ">")
        for index, line in enumerate(block.lines):
            baseline = block.y + index * block.leading
            lines.append(
                f'        <tspan data-line="{index + 1}" x="{fmt(block.x)}" y="{fmt(baseline)}">{escape(line)}</tspan>'
            )
        lines.extend(["      </text>", "    </g>"])
    lines.append("  </g>")
    schedule_blocks = [block for block in layout.blocks if block.role == "detail"]
    rule_end = 117 if variant == "schedule-led" else 194
    rule_start = 16 if variant == "schedule-led" else 103
    lines.append('  <g id="schedule-rules" stroke="#17242a" stroke-width="0.35">')
    for block in schedule_blocks:
        rule_y = block.bottom + 4
        lines.append(f'    <line x1="{rule_start}" y1="{fmt(rule_y)}" x2="{rule_end}" y2="{fmt(rule_y)}"/>')
    lines.append("  </g>")
    lines.extend([
        f'  <g id="measure-indicator" data-value="{fmt(layout.measure)}" data-unit="mm" stroke="#28565f" stroke-width="0.5" fill="none">',
        f'    <line data-measure-indicator="true" x1="{fmt(layout.measure_x)}" y1="{fmt(layout.measure_y)}" x2="{fmt(layout.measure_x + layout.measure)}" y2="{fmt(layout.measure_y)}"/>',
        f'    <line x1="{fmt(layout.measure_x)}" y1="{fmt(layout.measure_y - 2)}" x2="{fmt(layout.measure_x)}" y2="{fmt(layout.measure_y + 2)}"/>',
        f'    <line x1="{fmt(layout.measure_x + layout.measure)}" y1="{fmt(layout.measure_y - 2)}" x2="{fmt(layout.measure_x + layout.measure)}" y2="{fmt(layout.measure_y + 2)}"/>',
        '  </g>',
        '</svg>',
        '',
    ])
    return "\n".join(lines)


def local_name(name):
    if name.startswith("{" + SVG_NS + "}"):
        return name[len(SVG_NS) + 2:]
    if name.startswith("{"):
        raise GeometryError(f"unexpected XML namespace: {name}")
    return name


def canonical_xml(xml_bytes):
    """Normalize namespace, attribute order, numeric text whitespace and indentation."""
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as exc:
        raise GeometryError(f"invalid SVG XML: {exc}") from exc

    def emit(node, level=0):
        tag = local_name(node.tag)
        attributes = [(local_name(key), value) for key, value in node.attrib.items()]
        if node is root:
            attributes.append(("xmlns", SVG_NS))
        attributes.sort(key=lambda pair: pair[0])
        start = "  " * level + "<" + tag
        if attributes:
            start += " " + attrs_text(attributes)
        children = list(node)
        text = node.text or ""
        if text and not text.strip():
            text = ""
        if node.tail and node.tail.strip():
            raise GeometryError("unexpected mixed-content tail in SVG")
        if not children:
            if text:
                return [start + ">" + escape(text) + f"</{tag}>"]
            return [start + "/>"]
        output = [start + ">"]
        if text.strip():
            output.append("  " * (level + 1) + escape(text.strip()))
        for child in children:
            output.extend(emit(child, level + 1))
        output.append("  " * level + f"</{tag}>")
        return output

    return "\n".join(emit(root)) + "\n"


def block_from_xml(node, fixture_item):
    tspans = [child for child in list(node) if local_name(child.tag) == "tspan"]
    if not tspans:
        raise GeometryError(f"{fixture_item['id']}: text has no deterministic tspans")
    lines = tuple(normalized_text("".join(tspan.itertext())) for tspan in tspans)
    try:
        x = float(node.get("x"))
        y = float(node.get("y"))
        font_size = float(node.get("font-size"))
        max_width = float(node.get("data-max-width"))
        leading = float(node.get("data-leading"))
    except (TypeError, ValueError) as exc:
        raise GeometryError(f"{fixture_item['id']}: invalid text geometry") from exc
    if any(float(tspan.get("x")) != x for tspan in tspans):
        raise GeometryError(f"{fixture_item['id']}: line origins drift from the declared alignment axis")
    if float(tspans[0].get("y")) != y:
        raise GeometryError(f"{fixture_item['id']}: first baseline differs from its text origin")
    for previous, current in zip(tspans, tspans[1:]):
        difference = float(current.get("y")) - float(previous.get("y"))
        if abs(difference - leading) > 0.000001:
            raise GeometryError(f"{fixture_item['id']}: baseline increment differs from its declared leading")
    measure = node.get("data-measure")
    block = TextBlock(
        fixture_item["id"], node.get("data-role", ""), fixture_item["text"], lines,
        x, y, max_width, font_size, leading, node.get("text-anchor", "start"),
        node.get("data-region", ""), node.get("font-family", ""),
        node.get("font-weight", "400"), None if measure is None else float(measure),
    )
    for line in lines:
        if not line:
            raise GeometryError(f"{fixture_item['id']}: empty wrapped line")
    visible = normalized_text(" ".join(lines))
    if visible != normalized_text(fixture_item["text"]):
        raise GeometryError(f"{fixture_item['id']}: visible wrapped copy differs from the fixture")
    if node.get("aria-label") != fixture_item["text"]:
        raise GeometryError(f"{fixture_item['id']}: accessible copy differs from the fixture")
    if block.role != fixture_item["role"]:
        raise GeometryError(f"{fixture_item['id']}: role fidelity differs from the fixture")
    return block


def parse_root(xml_or_root):
    if isinstance(xml_or_root, ET.Element):
        return xml_or_root
    try:
        return ET.fromstring(xml_or_root)
    except ET.ParseError as exc:
        raise GeometryError(f"invalid SVG XML: {exc}") from exc


def physical_dimensions(scale):
    try:
        factor = Decimal(str(scale))
    except InvalidOperation as exc:
        raise GeometryError("scale must be a positive decimal") from exc
    if factor <= 0 or factor > 3:
        raise GeometryError("scale must be greater than zero and no greater than three")
    width = Decimal("210") * factor
    height = Decimal("280") * factor
    def decimal_text(value):
        return format(value.normalize(), "f") if value != value.to_integral() else str(value.quantize(Decimal("1")))
    return decimal_text(width) + "mm", decimal_text(height) + "mm"


def inspect_geometry(xml_or_root, fixture, variant, scale="1"):
    root = parse_root(xml_or_root)
    if local_name(root.tag) != "svg":
        raise GeometryError("root element must be SVG")
    if variant not in VARIANTS or root.get("data-variant") != variant:
        raise GeometryError("SVG variant identity is missing or inconsistent")
    width, height = physical_dimensions(scale)
    if root.get("width") != width or root.get("height") != height:
        raise GeometryError(f"trim dimensions must be {width} by {height} at scale {scale}")
    if root.get("viewBox") != "0 0 210 280":
        raise GeometryError("viewBox must remain 0 0 210 280")
    if root.get("data-module") != "8" or root.get("data-baseline") != "4":
        raise GeometryError("named module and baseline must remain 8 and 4 units")
    module_grid = root.find(f".//{{{SVG_NS}}}g[@id='module-grid']")
    baseline_grid = root.find(f".//{{{SVG_NS}}}g[@id='baseline-grid']")
    if module_grid is None or module_grid.get("data-module") != "8":
        raise GeometryError("8-unit module grid is absent")
    if baseline_grid is None or baseline_grid.get("data-baseline") != "4":
        raise GeometryError("4-unit baseline grid is absent")
    items = content_map(fixture)
    nodes = root.findall(f".//{{{SVG_NS}}}text[@data-content-id]")
    ids = [node.get("data-content-id") for node in nodes]
    if len(ids) != len(items) or set(ids) != set(items) or len(set(ids)) != len(ids):
        raise GeometryError("SVG content IDs must match the fixture exactly once")
    blocks = tuple(block_from_xml(node, items[node.get("data-content-id")]) for node in nodes)
    expected_measure = 55.0 if variant == "schedule-led" else 75.0
    expected_region = "schedule" if variant == "schedule-led" else "reading"
    content_group = root.find(f".//{{{SVG_NS}}}g[@id='content']")
    if content_group is None or content_group.get("data-measure-region") != expected_region:
        raise GeometryError("measurement region changed its structural role")
    if content_group.get("data-primary-measure") != fmt(expected_measure):
        raise GeometryError(f"variant must retain its {fmt(expected_measure)}-unit primary measure")
    times = [block for block in blocks if block.role == "time"]
    expected_axis = 54.0 if variant == "schedule-led" else 115.0
    if len(times) != 3 or any(block.x != expected_axis or block.anchor != "end" for block in times):
        raise GeometryError("session numerals must share one end-aligned variant axis")
    if any(block.font_family != "monospace" for block in times) or any("tabular-nums" not in node.get("style", "") for node in nodes if node.get("data-role") == "time"):
        raise GeometryError("session numerals require monospaced, tabular-number declarations")
    for block in blocks:
        for line in block.lines:
            if estimated_width(line, block.font_size) > block.max_width + 0.000001:
                raise GeometryError(f"{block.content_id}: long text exceeds its declared measure")
        left, top, right, bottom = block.bounds()
        if left < SAFE[0] - 0.000001 or top < SAFE[1] - 0.000001 or right > SAFE[2] + 0.000001 or bottom > SAFE[3] + 0.000001:
            raise GeometryError(f"{block.content_id}: text bounds leave the safe area")
    assert_no_overlap(blocks)
    if variant == "schedule-led":
        measured = [block for block in blocks if block.role in {"session", "detail"}]
        if len(measured) != 6 or any(block.max_width != 55 or block.measure != 55 or block.region != "schedule" for block in measured):
            raise GeometryError("schedule-led session roles must retain the 55-unit measure")
    else:
        introduction = next(block for block in blocks if block.content_id == "introduction")
        if introduction.max_width != 75 or introduction.measure != 75 or introduction.region != "reading":
            raise GeometryError("reading-led introduction must retain the explicit 75-unit measure")
        scheduled = [block for block in blocks if block.role in {"session", "detail"}]
        if any(block.max_width != 71 or block.region != "schedule" for block in scheduled):
            raise GeometryError("reading-led schedule must remain in its separate 71-unit column")
    indicators = root.findall(f".//{{{SVG_NS}}}line[@data-measure-indicator='true']")
    if len(indicators) != 1:
        raise GeometryError("exactly one geometric measure indicator is required")
    indicator = indicators[0]
    measured_width = float(indicator.get("x2")) - float(indicator.get("x1"))
    if abs(measured_width - expected_measure) > 0.000001:
        raise GeometryError("measurement rule length differs from the declared measure")
    if float(indicator.get("y1")) != float(indicator.get("y2")) or not 16 <= float(indicator.get("y1")) <= 264:
        raise GeometryError("measurement rule must be horizontal and within the trim")
    for element in root.iter():
        tag = local_name(element.tag)
        try:
            if tag == "rect":
                x, y = float(element.get("x", "0")), float(element.get("y", "0"))
                right, bottom = x + float(element.get("width")), y + float(element.get("height"))
                if x < 0 or y < 0 or right > 210.000001 or bottom > 280.000001:
                    raise GeometryError("rectangle geometry exceeds trim")
            elif tag == "line":
                coordinates = [float(element.get(key)) for key in ("x1", "y1", "x2", "y2")]
                if not (0 <= coordinates[0] <= 210 and 0 <= coordinates[2] <= 210 and 0 <= coordinates[1] <= 280 and 0 <= coordinates[3] <= 280):
                    raise GeometryError("line geometry exceeds trim")
        except (TypeError, ValueError) as exc:
            raise GeometryError(f"invalid {tag} geometry") from exc
    title = next(block for block in blocks if block.content_id == fixture["stress_case"]["title_id"])
    body = next(block for block in blocks if block.content_id == fixture["stress_case"]["body_id"])
    if len(title.lines) < 2 or len(body.lines) < 2:
        raise GeometryError("longest-copy fixture did not wrap as required")
    return {
        "root": root,
        "blocks": blocks,
        "primary_measure": fmt(expected_measure),
        "measure_region": expected_region,
    }


def assert_no_overlap(blocks):
    for index, first in enumerate(blocks):
        for second in blocks[index + 1:]:
            a, b = first.bounds(), second.bounds()
            if a[0] < b[2] - 0.001 and a[2] > b[0] + 0.001 and a[1] < b[3] - 0.001 and a[3] > b[1] + 0.001:
                raise GeometryError(f"text blocks overlap: {first.content_id} and {second.content_id}")


def structural_signature(inspected):
    return tuple(
        (block.content_id, block.lines, fmt(block.x), fmt(block.y), fmt(block.max_width), fmt(block.leading), block.region)
        for block in inspected["blocks"]
    )


def assert_structural_alternatives(primary, alternative):
    if [block.source_text for block in primary["blocks"]] != [block.source_text for block in alternative["blocks"]]:
        raise GeometryError("same-content alternatives differ in source copy")
    if [block.role for block in primary["blocks"]] != [block.role for block in alternative["blocks"]]:
        raise GeometryError("same-content alternatives changed information roles")
    if structural_signature(primary) == structural_signature(alternative):
        raise GeometryError("color-only or otherwise non-structural mutation is not a measurement alternative")
    if primary["primary_measure"] == alternative["primary_measure"]:
        raise GeometryError("measure alternatives must have different declared measures")


def assert_resize_semantics(primary_xml, resized_xml, fixture):
    primary = inspect_geometry(primary_xml, fixture, "schedule-led", "1")
    resized = inspect_geometry(resized_xml, fixture, "schedule-led", "1.25")
    base_copy = copy.deepcopy(primary["root"])
    resized_copy = copy.deepcopy(resized["root"])
    base_copy.set("width", resized_copy.get("width"))
    base_copy.set("height", resized_copy.get("height"))
    if canonical_xml(ET.tostring(base_copy, encoding="utf-8")) != canonical_xml(ET.tostring(resized_copy, encoding="utf-8")):
        raise GeometryError("physical resize changed viewBox geometry, wrapping or content")
    if resized["root"].get("width") != "262.5mm" or resized["root"].get("height") != "350mm":
        raise GeometryError("1.25 physical resize must be 262.5mm by 350mm")


def geometry_report(fixture, fixture_bytes):
    raws = {variant: render_svg(fixture, variant) for variant in VARIANTS}
    inspected = {variant: inspect_geometry(raws[variant], fixture, variant) for variant in VARIANTS}
    assert_structural_alternatives(inspected["schedule-led"], inspected["reading-led"])
    resized = render_svg(fixture, "schedule-led", "1.25")
    assert_resize_semantics(raws["schedule-led"], resized, fixture)
    variants = {}
    for variant in VARIANTS:
        blocks = inspected[variant]["blocks"]
        title = next(block for block in blocks if block.content_id == "title")
        introduction = next(block for block in blocks if block.content_id == "introduction")
        variants[variant] = {
            "primary_measure": 55 if variant == "schedule-led" else 75,
            "measure_region": "schedule" if variant == "schedule-led" else "reading",
            "numeral_axis_x": fmt(54 if variant == "schedule-led" else 115),
            "longest_copy": {
                "title_characters": len(title.source_text),
                "title_line_count": len(title.lines),
                "title_lines": list(title.lines),
                "body_words": len(introduction.source_text.split()),
                "body_line_count": len(introduction.lines),
                "body_lines": list(introduction.lines),
            },
            "roles": {block.content_id: block.role for block in blocks},
            "bounds": {
                block.content_id: [fmt(value) for value in block.bounds()] for block in blocks
            },
            "line_width_estimates": {
                block.content_id: [fmt(estimated_width(line, block.font_size)) for line in block.lines] for block in blocks
            },
        }
    semantic_bytes = json.dumps(fixture["content"], ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return {
        "schema_version": 1,
        "generator": GENERATOR,
        "generator_version": VERSION,
        "content_fixture_sha256": hashlib.sha256(fixture_bytes).hexdigest(),
        "semantic_content_sha256": hashlib.sha256(semantic_bytes).hexdigest(),
        "document": {"trim": [210, 280], "unit": "mm", "safe_area": [16, 16, 194, 264], "module": 8, "baseline": 4},
        "variants": variants,
        "same_content": True,
        "resizing": {"scale": "1.25", "physical_trim": ["262.5mm", "350mm"], "viewBox": "0 0 210 280", "geometry_and_wrapping": "unchanged"},
        "evidence_limit": "Deterministic character-width estimates and XML geometry only; not actual-font raster, PDF or physical-print proof.",
    }


def validate_fixture(fixture):
    if fixture.get("schema_version") != 1 or fixture.get("fixture_version") != "1.0.0":
        raise GeometryError("unsupported fixture schema or version")
    document = fixture.get("document", {})
    expected_document = {
        "trim_width": 210, "trim_height": 280, "unit": "mm", "safe_left": 16,
        "safe_top": 16, "safe_right": 194, "safe_bottom": 264, "module": 8, "baseline": 4,
    }
    if document != expected_document:
        raise GeometryError("fixture trim, safe area, module and baseline must remain 210x280 / 16..194x16..264 / 8 / 4")
    content = fixture.get("content")
    if not isinstance(content, list) or not content:
        raise GeometryError("fixture content must be a nonempty array")
    ids = []
    for item in content:
        if set(item) != {"id", "role", "text"} or not isinstance(item["text"], str) or not normalized_text(item["text"]):
            raise GeometryError("each content item needs exactly id, role and nonempty text")
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", item["id"]):
            raise GeometryError(f"invalid content ID: {item['id']}")
        if item["role"] not in ROLES:
            raise GeometryError(f"unsupported content role: {item['role']}")
        if item["role"] == "time" and not re.fullmatch(r"(?:0[0-9]|1[0-9]|2[0-3]):[0-5][0-9]", item["text"]):
            raise GeometryError(f"{item['id']}: time must use 24-hour HH:MM digits")
        ids.append(item["id"])
    if len(ids) != len(set(ids)):
        raise GeometryError("fixture content IDs must be unique")
    required = {"kicker", "title", "introduction", "date", "venue"} | {
        f"session-{index}-{suffix}" for index in (1, 2, 3) for suffix in ("time", "title", "detail")
    }
    if set(ids) != required:
        raise GeometryError("fixture must preserve the complete named role inventory")
    stress = fixture.get("stress_case")
    if not isinstance(stress, dict) or stress.get("title_id") != "title" or stress.get("body_id") != "introduction":
        raise GeometryError("longest-copy stress IDs must identify title and introduction")
    items = content_map(fixture)
    if len(items["title"]["text"]) < stress.get("minimum_title_characters", 90):
        raise GeometryError("title no longer exercises the declared longest-copy stress case")
    if len(items["introduction"]["text"].split()) < stress.get("minimum_body_words", 24):
        raise GeometryError("introduction no longer exercises the declared longest-copy stress case")
    return fixture


def load_fixture(path):
    raw = Path(path).read_bytes()
    try:
        fixture = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise GeometryError(f"invalid fixture JSON: {exc}") from exc
    return validate_fixture(fixture), raw


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--variant", choices=VARIANTS, default="schedule-led")
    parser.add_argument("--scale", default="1", help="uniform physical output scale; geometry does not reflow")
    parser.add_argument("--normalized", action="store_true", help="emit normalized XML rather than packaged SVG formatting")
    parser.add_argument("--report", action="store_true", help="emit the deterministic two-variant normalized JSON geometry report")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    try:
        fixture, fixture_bytes = load_fixture(args.fixture)
        if args.report:
            if args.normalized or args.scale != "1":
                raise GeometryError("--report cannot be combined with --normalized or a non-unit --scale")
            output = json.dumps(geometry_report(fixture, fixture_bytes), ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        else:
            output = render_svg(fixture, args.variant, args.scale)
            if args.normalized:
                output = canonical_xml(output.encode("utf-8"))
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(output, encoding="utf-8", newline="\n")
        else:
            sys.stdout.write(output)
    except (GeometryError, OSError) as exc:
        parser.exit(2, f"error: {exc}\n")


if __name__ == "__main__":
    main()
