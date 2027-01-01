#!/usr/bin/env python3
"""Compose deterministic original three-sheet programme sequences as inspectable SVG."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape, quoteattr

GENERATOR = "helix-editorial-sequence-core"
VERSION = "1.0.0"
SVG_NS = "http" + "://" + "www.w3.org/2000/svg"
ENCODED_SVG_NS = "http&#x3A;//www.w3.org/2000/svg"
SEQUENCES = {
    "field-order": ("source", "crossing", "after"),
    "attention-order": ("crossing", "source", "after"),
}
TRIM = (3.0, 3.0, 297.0, 420.0)
OUTER = (303.0, 426.0)
SAFE = (21.0, 21.0, 282.0, 405.0)
BASELINE = 7.0


class SequenceGeometryError(ValueError):
    """Content, pagination, trim or measured geometry violates the fixture."""


def fmt(value):
    number = float(value)
    if abs(number) < 0.0000001:
        number = 0.0
    text = f"{number:.4f}".rstrip("0").rstrip(".")
    return text or "0"


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def normalized_json(data):
    return json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def glyph_width(text, size):
    """Conservative original layout heuristic, explicitly not font raster metrics."""
    width = 0.0
    for char in text:
        if char == " ":
            factor = 0.30
        elif char in "iljI.,:;/|'!()[]—-":
            factor = 0.31
        elif char in "mwMW":
            factor = 0.88
        elif char.isupper():
            factor = 0.66
        elif char.isdigit():
            factor = 0.59
        else:
            factor = 0.55
        width += factor * size
    return width


def wrap_copy(text, measure, size, content_id):
    words = " ".join(text.split()).split(" ")
    if not words or not words[0]:
        raise SequenceGeometryError(f"{content_id}: source copy must not be empty")
    rows = []
    current = ""
    for word in words:
        if glyph_width(word, size) > measure + 0.000001:
            raise SequenceGeometryError(f"{content_id}: unbreakable token exceeds {fmt(measure)}mm column")
        proposal = word if not current else current + " " + word
        if current and glyph_width(proposal, size) > measure + 0.000001:
            rows.append(current)
            current = word
        else:
            current = proposal
    if current:
        rows.append(current)
    return tuple(rows)


@dataclass(frozen=True)
class Block:
    content_id: str
    role: str
    text: str
    lines: tuple
    x: float
    y: float
    measure: float
    size: float
    leading: float
    column: str
    anchor: str = "start"
    weight: str = "400"
    family: str = "sans-serif"

    @property
    def width(self):
        return max(glyph_width(line, self.size) for line in self.lines)

    @property
    def bounds(self):
        left = self.x - self.width if self.anchor == "end" else self.x
        right = self.x if self.anchor == "end" else self.x + self.width
        top = self.y - self.size
        bottom = self.y + (len(self.lines) - 1) * self.leading + self.size * 0.32
        return (left, top, right, bottom)


def block(content_id, role, text, x, y, measure, size, leading, column, anchor="start", weight="400", family="sans-serif", wrap=True):
    lines = wrap_copy(text, measure, size, content_id) if wrap else (text,)
    return Block(content_id, role, text, lines, float(x), float(y), float(measure), float(size), float(leading), column, anchor, weight, family)


def piece_map(fixture):
    return {piece["id"]: piece for piece in fixture["pieces"]}


def semantic_inventory(fixture):
    """Per-piece source semantics; generated page counters are deliberately separate."""
    programme = fixture["programme"]
    inventory = {}
    for piece in fixture["pieces"]:
        inventory[piece["id"]] = [
            {"content_id": f"{piece['id']}:series", "role": "series", "text": programme["series"]},
            {"content_id": f"{piece['id']}:season", "role": "season", "text": programme["season"]},
            {"content_id": f"{piece['id']}:strand", "role": "strand", "text": piece["strand"]},
            {"content_id": f"{piece['id']}:title", "role": "title", "text": piece["title"]},
            {"content_id": f"{piece['id']}:summary", "role": "summary", "text": piece["summary"]},
            {"content_id": f"{piece['id']}:detail", "role": "detail", "text": piece["detail"]},
            {"content_id": f"{piece['id']}:speaker", "role": "speaker", "text": piece["speaker"]},
            {"content_id": f"{piece['id']}:date", "role": "date", "text": piece["date"]},
            {"content_id": f"{piece['id']}:time", "role": "time", "text": piece["time"]},
            {"content_id": f"{piece['id']}:venue", "role": "venue", "text": programme["venue"]},
            {"content_id": f"{piece['id']}:admission", "role": "admission", "text": programme["admission"]},
            {"content_id": f"{piece['id']}:disclosure", "role": "disclosure", "text": programme["disclosure"]},
        ]
    return inventory


def compose_page(fixture, sequence, page_number):
    if sequence not in SEQUENCES:
        raise SequenceGeometryError(f"unknown sequence: {sequence}")
    if page_number not in (1, 2, 3):
        raise SequenceGeometryError("page number must be 1, 2 or 3")
    piece_id = SEQUENCES[sequence][page_number - 1]
    piece = piece_map(fixture)[piece_id]
    programme = fixture["programme"]
    blocks = [
        block(f"{piece_id}:series", "series", programme["series"], 21, 32, 130, 5.3, BASELINE, "masthead-left", weight="700"),
        block(f"{piece_id}:season", "season", programme["season"], 282, 32, 107, 3.8, 6, "masthead-right", anchor="end", weight="600"),
        block(f"{piece_id}:strand", "strand", piece["strand"], 21, 55, 150, 4, BASELINE, "strand", weight="700"),
        block(f"{piece_id}:title", "title", piece["title"], 21, 88, 170, 12, 13.5, "reading-main", weight="700"),
    ]
    title = blocks[-1]
    summary_y = max(143.0, title.bounds[3] + 24)
    blocks.append(block(f"{piece_id}:summary", "summary", piece["summary"], 21, summary_y, 132, 5.1, 7.6, "reading-main"))
    summary = blocks[-1]
    detail_y = max(239.0, summary.bounds[3] + 17)
    blocks.extend([
        block(f"{piece_id}:detail", "detail", piece["detail"], 21, detail_y, 132, 4.1, 6.3, "reading-main"),
        block(f"{piece_id}:speaker", "speaker", piece["speaker"], 176, 286, 106, 4.2, 6.3, "context-right", weight="600"),
        block(f"{piece_id}:date", "date", piece["date"], 21, 350, 74, 4.5, BASELINE, "metadata-date", weight="700"),
        block(f"{piece_id}:time", "time", piece["time"], 112, 350, 43, 4.5, BASELINE, "metadata-time", family="monospace"),
        block(f"{piece_id}:venue", "venue", programme["venue"], 177, 350, 105, 4.5, BASELINE, "metadata-venue"),
        block(f"{piece_id}:admission", "admission", programme["admission"], 21, 380, 165, 3.7, 6, "footer-left"),
        block(f"{piece_id}:disclosure", "disclosure", programme["disclosure"], 21, 396, 205, 3.2, 5, "footer-left"),
        block(f"{piece_id}:page", "page-number", f"{page_number:02d} / 03", 282, 399, 38, 4.5, BASELINE, "pagination", anchor="end", weight="700", family="monospace", wrap=False),
    ])
    document = Page(sequence, page_number, piece_id, piece["density"], tuple(blocks), tuple(piece["levels"]))
    assert_page(document, fixture)
    return document


@dataclass(frozen=True)
class Page:
    sequence: str
    page_number: int
    piece_id: str
    density: str
    blocks: tuple
    levels: tuple


def overlaps(first, second):
    a, b = first.bounds, second.bounds
    return a[0] < b[2] - 0.001 and a[2] > b[0] + 0.001 and a[1] < b[3] - 0.001 and a[3] > b[1] + 0.001


def assert_page(page, fixture):
    expected = {entry["content_id"]: entry for entry in semantic_inventory(fixture)[page.piece_id]}
    expected[f"{page.piece_id}:page"] = {"role": "page-number"}
    actual = [item.content_id for item in page.blocks]
    if len(actual) != len(set(actual)) or set(actual) != set(expected):
        raise SequenceGeometryError(f"{page.sequence} page {page.page_number}: content IDs differ from source inventory")
    for item in page.blocks:
        if item.role != expected[item.content_id]["role"]:
            raise SequenceGeometryError(f"{item.content_id}: role fidelity failure")
        for line in item.lines:
            if glyph_width(line, item.size) > item.measure + 0.000001:
                raise SequenceGeometryError(f"{item.content_id}: wrapped line exceeds declared column")
        left, top, right, bottom = item.bounds
        if left < SAFE[0] - 0.000001 or top < SAFE[1] - 0.000001 or right > SAFE[2] + 0.000001 or bottom > SAFE[3] + 0.000001:
            raise SequenceGeometryError(f"{item.content_id}: text leaves trim-safe bounds {fmt(left)},{fmt(top)},{fmt(right)},{fmt(bottom)}")
    for index, item in enumerate(page.blocks):
        for other in page.blocks[index + 1:]:
            if overlaps(item, other):
                raise SequenceGeometryError(f"text columns overlap: {item.content_id} / {other.content_id}")
    expected_counter = f"{page.page_number:02d} / 03"
    counter = next(item for item in page.blocks if item.role == "page-number")
    if counter.text != expected_counter or counter.lines != (expected_counter,):
        raise SequenceGeometryError("pagination counter does not match sequence position")
    stress = fixture["stress_case"]
    if len(piece_map(fixture)[stress["long_title_id"]]["title"]) < stress["minimum_title_characters"]:
        raise SequenceGeometryError("long-title stress fixture is too short")
    if len(piece_map(fixture)[stress["long_summary_id"]]["summary"].split()) < stress["minimum_summary_words"]:
        raise SequenceGeometryError("long-summary stress fixture is too short")
    title = next(item for item in page.blocks if item.role == "title")
    summary = next(item for item in page.blocks if item.role == "summary")
    if page.piece_id == stress["long_title_id"] and len(title.lines) < 3:
        raise SequenceGeometryError("long title did not exercise its wrap constraint")
    if page.piece_id == stress["long_summary_id"] and len(summary.lines) < 5:
        raise SequenceGeometryError("long summary did not exercise its column constraint")


def svg_attributes(attributes, namespace=False):
    result = []
    for key, value in attributes:
        if key == "xmlns" and namespace:
            result.append(f'xmlns="{ENCODED_SVG_NS}"')
        else:
            result.append(f"{key}={quoteattr(str(value))}")
    return " ".join(result)


def crop_marks():
    """Eight marks confined to the 3mm bleed, never entering trim."""
    return [
        (0, 3, 2, 3, "top-left-horizontal"), (3, 0, 3, 2, "top-left-vertical"),
        (301, 3, 303, 3, "top-right-horizontal"), (300, 0, 300, 2, "top-right-vertical"),
        (0, 423, 2, 423, "bottom-left-horizontal"), (3, 424, 3, 426, "bottom-left-vertical"),
        (301, 423, 303, 423, "bottom-right-horizontal"), (300, 424, 300, 426, "bottom-right-vertical"),
    ]


def render_svg(fixture, sequence, page_number):
    page = compose_page(fixture, sequence, page_number)
    piece = piece_map(fixture)[page.piece_id]
    lines = [
        '<svg ' + svg_attributes([
            ("xmlns", SVG_NS), ("width", "303mm"), ("height", "426mm"),
            ("viewBox", "0 0 303 426"), ("data-generator", GENERATOR),
            ("data-generator-version", VERSION), ("data-sequence", sequence),
            ("data-page", page_number), ("data-piece", page.piece_id),
            ("data-trim-mm", "297x420"), ("data-bleed-mm", 3),
            ("data-baseline-mm", 7), ("data-columns", 12),
        ], namespace=True) + '>',
        f'  <title>{escape(fixture["programme"]["series"])} — {escape(piece["title"])}</title>',
        '  <desc>Original fictional programme sheet with 297 by 420 millimetre trim, 3 millimetre bleed and procedural level bars. No PDF or physical proof is represented.</desc>',
        f'  <metadata>{GENERATOR} {VERSION}; deterministic generic-font estimates; original fixture</metadata>',
        '  <rect id="paper-and-bleed" x="0" y="0" width="303" height="426" fill="#e8eeeb"/>',
        '  <rect id="trim" data-trim="true" x="3" y="3" width="297" height="420" fill="none" stroke="#526c70" stroke-width="0.25"/>',
        '  <rect id="safe-area" data-safe="true" x="21" y="21" width="261" height="384" fill="none" stroke="#8ca0a4" stroke-width="0.18" stroke-dasharray="1 2"/>',
        '  <g id="crop-marks" stroke="#142c33" stroke-width="0.25">',
    ]
    for x1, y1, x2, y2, name in crop_marks():
        lines.append(f'    <line data-crop="{name}" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}"/>')
    lines.extend([
        '  </g>',
        '  <g id="fixed-recognition-rules" stroke="#142c33" fill="none">',
        '    <line x1="21" y1="40" x2="282" y2="40" stroke-width="0.7"/>',
        '    <line x1="21" y1="328" x2="282" y2="328" stroke-width="0.7"/>',
        '    <line x1="99" y1="338" x2="99" y2="365" stroke-width="0.25"/>',
        '    <line x1="166" y1="338" x2="166" y2="365" stroke-width="0.25"/>',
        '  </g>',
        f'  <g id="level-instrument" data-piece="{page.piece_id}" data-density="{page.density}" aria-label="Original procedural bars from the {page.piece_id} level array">',
    ])
    for index, value in enumerate(page.levels):
        x = 196 + index * 12
        height = value * 2.1
        y = 245 - height
        fill = "#9a4b24" if index in (3, 6) else "#155c66"
        lines.append(f'    <rect data-level-index="{index}" data-level-value="{value}" x="{x}" y="{fmt(y)}" width="7" height="{fmt(height)}" fill="{fill}"/>')
    lines.extend([
        '    <line x1="196" y1="245" x2="282" y2="245" stroke="#142c33" stroke-width="0.5"/>',
        f'    <text x="196" y="258" fill="#425760" font-family="monospace" font-size="3.5">LEVEL ARRAY / {page.piece_id.upper()} / SYNTHETIC</text>',
        '  </g>',
        '  <g id="source-content">',
    ])
    for item in page.blocks:
        attrs = [
            ("data-content-id", item.content_id), ("data-semantic-role", item.role),
            ("data-column", item.column), ("data-measure", fmt(item.measure)),
            ("x", fmt(item.x)), ("y", fmt(item.y)), ("font-size", fmt(item.size)),
            ("font-family", item.family), ("font-weight", item.weight),
            ("fill", "#142c33"), ("aria-label", item.text),
        ]
        if item.anchor != "start":
            attrs.append(("text-anchor", item.anchor))
        lines.append(f'    <text id="text-{item.content_id}" {svg_attributes(attrs)}>')
        for line_index, text in enumerate(item.lines):
            y = item.y + line_index * item.leading
            lines.append(f'      <tspan data-line="{line_index + 1}" data-leading="{fmt(item.leading)}" x="{fmt(item.x)}" y="{fmt(y)}">{escape(text)}</tspan>')
        lines.append('    </text>')
    lines.extend(['  </g>', '</svg>', ''])
    return "\n".join(lines)


def local_name(name):
    if name.startswith("{" + SVG_NS + "}"):
        return name[len(SVG_NS) + 2:]
    if name.startswith("{"):
        raise SequenceGeometryError(f"unexpected namespace: {name}")
    return name


def canonical_xml(raw):
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        raise SequenceGeometryError(f"invalid SVG XML: {exc}") from exc

    def emit(node, depth=0):
        tag = local_name(node.tag)
        attrs = sorted((local_name(key), value) for key, value in node.attrib.items())
        if node is root:
            attrs.append(("xmlns", SVG_NS))
            attrs.sort()
        prefix = "  " * depth
        opening = prefix + "<" + tag + ((" " + svg_attributes(attrs)) if attrs else "")
        children = list(node)
        text = (node.text or "").strip()
        if node.tail and node.tail.strip():
            raise SequenceGeometryError("unexpected mixed XML content")
        if not children:
            return opening + (f">{escape(text)}</{tag}>" if text else "/>")
        parts = [opening + ">"]
        if text:
            parts.append("  " * (depth + 1) + escape(text))
        for child in children:
            parts.append(emit(child, depth + 1))
        parts.append(prefix + f"</{tag}>")
        return "\n".join(parts)
    return emit(root) + "\n"


def inspect_svg(raw_or_root, fixture, sequence, page_number):
    page = compose_page(fixture, sequence, page_number)
    root = raw_or_root if isinstance(raw_or_root, ET.Element) else ET.fromstring(raw_or_root)
    if root.get("width") != "303mm" or root.get("height") != "426mm" or root.get("viewBox") != "0 0 303 426":
        raise SequenceGeometryError("outer bleed dimensions or viewBox changed")
    if root.get("data-trim-mm") != "297x420" or root.get("data-bleed-mm") != "3":
        raise SequenceGeometryError("trim/bleed declaration changed")
    if root.get("data-sequence") != sequence or root.get("data-page") != str(page_number) or root.get("data-piece") != page.piece_id:
        raise SequenceGeometryError("sequence, page or piece identity drift")
    trim = root.find(f".//{{{SVG_NS}}}rect[@id='trim']")
    if trim is None or [float(trim.get(name)) for name in ("x", "y", "width", "height")] != list(TRIM):
        raise SequenceGeometryError("trim rectangle changed")
    crops = root.findall(f".//{{{SVG_NS}}}line[@data-crop]")
    actual_crops = [(float(node.get("x1")), float(node.get("y1")), float(node.get("x2")), float(node.get("y2")), node.get("data-crop")) for node in crops]
    if actual_crops != crop_marks():
        raise SequenceGeometryError("crop-mark geometry changed")
    for x1, y1, x2, y2, _ in actual_crops:
        for x, y in ((x1, y1), (x2, y2)):
            inside_trim = TRIM[0] < x < TRIM[0] + TRIM[2] and TRIM[1] < y < TRIM[1] + TRIM[3]
            if inside_trim:
                raise SequenceGeometryError("crop mark intrudes into trimmed sheet")
    expected_blocks = {item.content_id: item for item in page.blocks}
    nodes = root.findall(f".//{{{SVG_NS}}}text[@data-content-id]")
    if len(nodes) != len(expected_blocks):
        raise SequenceGeometryError("text content inventory changed")
    parsed = []
    for node in nodes:
        content_id = node.get("data-content-id")
        if content_id not in expected_blocks:
            raise SequenceGeometryError(f"unexpected content node: {content_id}")
        expected = expected_blocks[content_id]
        if node.get("data-semantic-role") != expected.role or node.get("aria-label") != expected.text:
            raise SequenceGeometryError(f"{content_id}: source role or accessible text drift")
        for key, wanted in (("x", expected.x), ("y", expected.y), ("data-measure", expected.measure), ("font-size", expected.size)):
            try:
                actual = float(node.get(key))
            except (TypeError, ValueError) as exc:
                raise SequenceGeometryError(f"{content_id}: invalid {key}") from exc
            if abs(actual - wanted) > 0.000001:
                raise SequenceGeometryError(f"{content_id}: {key} geometry differs from composed page")
        tspans = list(node)
        lines = tuple("".join(tspan.itertext()) for tspan in tspans)
        if lines != expected.lines:
            raise SequenceGeometryError(f"{content_id}: visible wrapped text or line breaks changed")
        for index, tspan in enumerate(tspans):
            wanted_y = expected.y + index * expected.leading
            if abs(float(tspan.get("y")) - wanted_y) > 0.000001 or abs(float(tspan.get("x")) - expected.x) > 0.000001:
                raise SequenceGeometryError(f"{content_id}: baseline or alignment axis changed")
        parsed.append(expected)
    if {item.content_id for item in parsed} != set(expected_blocks):
        raise SequenceGeometryError("one or more source content nodes are missing")
    level_nodes = root.findall(f".//{{{SVG_NS}}}rect[@data-level-index]")
    if [int(node.get("data-level-value")) for node in level_nodes] != list(page.levels):
        raise SequenceGeometryError("procedural level array changed")
    return page


def sequence_report(fixture, raw_fixture=None):
    raw_fixture = raw_fixture if raw_fixture is not None else normalized_json(fixture).encode("utf-8")
    pages = {}
    for sequence in SEQUENCES:
        entries = []
        for page_number in (1, 2, 3):
            page = compose_page(fixture, sequence, page_number)
            entries.append({
                "page": page_number,
                "piece_id": page.piece_id,
                "density": page.density,
                "pagination": f"{page_number:02d} / 03",
                "blocks": [
                    {
                        "content_id": item.content_id,
                        "role": item.role,
                        "column": item.column,
                        "measure_mm": float(fmt(item.measure)),
                        "lines": list(item.lines),
                        "bounds_mm": [float(fmt(value)) for value in item.bounds],
                        "font_size": item.size,
                        "leading": item.leading,
                    }
                    for item in page.blocks
                ],
                "level_array": list(page.levels),
                "trim_mm": [297, 420],
                "safe_bounds_mm": list(SAFE),
                "crop_marks_outside_trim": True,
            })
        pages[sequence] = entries
    return {
        "schema_version": 1,
        "generator": GENERATOR,
        "generator_version": VERSION,
        "content_fixture_sha256": sha256_bytes(raw_fixture),
        "semantic_inventory": semantic_inventory(fixture),
        "sequences": pages,
        "same_semantic_content": True,
        "structural_delta": "field-order calm/dense/transition changes to attention-order dense/calm/transition; per-piece roles and strings are unchanged, while piece positions and generated page numbers change.",
        "document": fixture["document"],
        "width_method": "Deterministic conservative character factors in mm; not actual font metrics or a raster measurement.",
        "evidence_boundary": "Normalized SVG/JSON geometry only until an actual raster, PDF or physical output is separately generated and inspected.",
    }


def assert_sequence_alternatives(primary_report, alternative_report=None):
    primary = primary_report
    alternative = alternative_report or primary_report
    if primary["semantic_inventory"] != alternative["semantic_inventory"]:
        raise SequenceGeometryError("alternative changed source semantics")
    primary_order = [page["piece_id"] for page in primary["sequences"]["field-order"]]
    alternative_order = [page["piece_id"] for page in alternative["sequences"]["attention-order"]]
    if sorted(primary_order) != sorted(alternative_order) or primary_order == alternative_order:
        raise SequenceGeometryError("non-structural sequence alternative: real order change required")
    for sequence in SEQUENCES:
        for expected_page, page in enumerate(primary["sequences"][sequence], 1):
            if page["page"] != expected_page or page["pagination"] != f"{expected_page:02d} / 03":
                raise SequenceGeometryError("pagination does not match normalized sequence position")


def load_fixture(path):
    raw = Path(path).read_bytes()
    return json.loads(raw.decode("utf-8")), raw


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--sequence", choices=sorted(SEQUENCES), default="field-order")
    parser.add_argument("--page", type=int, choices=(1, 2, 3), default=1)
    parser.add_argument("--report", action="store_true")
    parser.add_argument("--normalized", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    fixture, raw = load_fixture(args.fixture)
    if args.report:
        result = normalized_json(sequence_report(fixture, raw))
    else:
        result = render_svg(fixture, args.sequence, args.page)
        if args.normalized:
            result = canonical_xml(result)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(result, encoding="utf-8", newline="\n")
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
