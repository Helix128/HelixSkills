#!/usr/bin/env python3
"""Generate and inspect two original semantic editorial-reading compositions."""

from __future__ import annotations

import argparse
import hashlib
from html import escape
from html.parser import HTMLParser
import json
from pathlib import Path
import re

GENERATOR = "helix-editorial-reading-core"
VERSION = "1.2.0"
VARIANTS = {
    "paced": "composition-spreads",
    "linear": "composition-linear",
}
ROLES = {
    "title": "article-title",
    "dek": "article-deck",
    "author": "byline",
    "publication": "publication",
    "disclosure": "disclosure",
    "paragraph": "paragraph",
    "quote": "quotation",
    "chapter": "chapter-heading",
    "note": "endnote",
    "chart-title": "figure-title",
    "chart-caption": "figure-caption",
    "chart-summary": "figure-summary",
}


class ReadingContractError(ValueError):
    """The generated document no longer preserves its reading contract."""


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def normalized_json(value):
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def source_blocks(fixture):
    """Canonical semantic inventory shared byte-for-byte by both structures."""
    article = fixture["article"]
    blocks = [
        ("article-publication", ROLES["publication"], article["publication"]),
        ("article-title", ROLES["title"], article["title"]),
        ("article-dek", ROLES["dek"], article["dek"]),
        ("article-author", ROLES["author"], article["author"]),
        ("article-disclosure", ROLES["disclosure"], article["disclosure"]),
    ]
    for section in fixture["sections"]:
        blocks.append((f"heading-{section['id']}", ROLES["chapter"], section["title"]))
        for block in section["blocks"]:
            if block["type"] == "figure":
                blocks.extend([
                    ("chart-summary", ROLES["chart-summary"], fixture["chart"]["accessible_summary"]),
                    ("chart-title", ROLES["chart-title"], fixture["chart"]["title"]),
                    ("chart-caption", ROLES["chart-caption"], fixture["chart"]["caption"]),
                ])
            else:
                blocks.append((block["id"], ROLES[block["type"]], block["text"]))
    for note in fixture["notes"]:
        blocks.append((f"endnote-{note['id']}", ROLES["note"], note["text"]))
    return [{"content_id": key, "role": role, "text": text} for key, role, text in blocks]


def content_attributes(content_id, role):
    return f'data-source-content="true" data-content-id="{escape(content_id)}" data-semantic-role="{escape(role)}"'


def note_references(block):
    references = []
    for note_id in block.get("notes", []):
        number = note_id and {"station-note": 1, "sampling-note": 2, "instrument-note": 3}[note_id]
        ref_id = f"note-ref-{note_id}-{block['id']}"
        references.append(
            f'<sup><a id="{ref_id}" data-note-reference="{note_id}" href="#note-{note_id}" '
            f'role="doc-noteref" aria-label="Footnote {number}: {note_id}">[{number}]</a></sup>'
        )
    if not references:
        return ""
    return '<span class="reference-run" aria-label="Notes for the preceding paragraph">' + "".join(references) + "</span>\n"


def chart_svg(fixture):
    observations = fixture["chart"]["observations"]
    heights = [row["height_mm"] for row in observations if row["height_mm"] is not None]
    low, high = min(heights) - 10, max(heights) + 10
    points = []
    for index, row in enumerate(observations):
        x = 70 + index * 94
        if row["height_mm"] is None:
            points.append(None)
        else:
            y = 210 - (row["height_mm"] - low) / (high - low) * 145
            points.append((x, round(y, 3)))
    lines = [
        '<svg class="wake-chart" viewBox="0 0 860 340" role="img" aria-labelledby="chart-svg-title chart-svg-desc">',
        f'<title id="chart-svg-title">{escape(fixture["chart"]["title"])}</title>',
        f'<desc id="chart-svg-desc" {content_attributes("chart-summary", ROLES["chart-summary"])}>{escape(fixture["chart"]["accessible_summary"])}</desc>',
        '<g aria-hidden="true" fill="none" stroke="#789098" stroke-width="1">',
        '<path d="M60 35V235H820"/><path d="M60 80H820M60 125H820M60 170H820" stroke-dasharray="3 7"/>',
        '</g>',
    ]
    segment = []
    for point in points + [None]:
        if point is None:
            if segment:
                path = " ".join(("M" if i == 0 else "L") + f"{x} {y}" for i, (x, y) in enumerate(segment))
                lines.append(f'<path aria-hidden="true" d="{path}" fill="none" stroke="#155c66" stroke-width="5" stroke-linecap="square"/>')
                segment = []
        else:
            segment.append(point)
    for index, (row, point) in enumerate(zip(observations, points)):
        x = 70 + index * 94
        lines.append(f'<text class="chart-label chart-time-label" data-observation-index="{index}" aria-hidden="true" x="{x}" y="292" text-anchor="middle" fill="#172630" font-family="sans-serif" font-size="20">{row["time"]}</text>')
        if point is None:
            lines.extend([
                f'<path aria-hidden="true" d="M{x} 55V220" stroke="#7c4800" stroke-width="2" stroke-dasharray="5 7"/>',
                f'<text class="chart-label chart-missing-label" data-observation-index="{index}" aria-hidden="true" x="{x}" y="322" text-anchor="middle" fill="#7c4800" font-family="sans-serif" font-size="20">missing</text>',
            ])
        else:
            _, y = point
            lines.append(f'<rect aria-hidden="true" x="{x - 5}" y="{y - 5}" width="10" height="10" fill="#155c66"/>')
            disturbance_height = row["disturbance"] * 7
            lines.append(f'<path class="chart-disturbance-tick" data-observation-index="{index}" aria-hidden="true" d="M{x} 239v{disturbance_height}" stroke="#7c4800" stroke-width="5"/>')
    lines.append('<text class="chart-label chart-axis-label" aria-hidden="true" x="60" y="24" fill="#425760" font-family="sans-serif" font-size="20">LOCAL HEIGHT / MM · SYNTHETIC DATA</text>')
    lines.append('</svg>')
    return "\n".join(lines)


def observation_table(fixture):
    rows = []
    for index, row in enumerate(fixture["chart"]["observations"]):
        height = "not observed" if row["height_mm"] is None else str(row["height_mm"])
        disturbance = "not observed" if row["disturbance"] is None else str(row["disturbance"])
        rows.append(
            f'<tr data-observation-index="{index}"><th scope="row">{row["time"]}</th>'
            f'<td>{height}</td><td>{disturbance}</td></tr>'
        )
    table_head = (
        '<thead><tr><th scope="col">Time</th><th scope="col">Height (mm)</th><th scope="col">Disturbance</th></tr></thead>'
    )
    table_caption = '<caption>Synthetic field observations; missing means deliberately unobserved.</caption>'
    table_body = '<tbody>' + "".join(rows) + '</tbody>'
    return (
        '<div class="chart-mobile-alternative">'
        '<p>Large-text alternative to the scaled SVG labels. Values match the drawing and expandable table.</p>'
        '<table class="data-table">' + table_caption + table_head + table_body + '</table></div>'
        '<details><summary>Read the nine observations behind the drawing</summary>'
        '<table class="data-table">' + table_caption + table_head + table_body + '</table></details>'
    )


def render_html(fixture, variant):
    if variant not in VARIANTS:
        raise ReadingContractError(f"unknown variant: {variant}")
    article = fixture["article"]
    alternate = "linear.html" if variant == "paced" else "index.html"
    alternate_label = "Read the linear composition" if variant == "paced" else "Read the paced-spread composition"
    lines = [
        '<!doctype html>',
        '<html lang="en" dir="ltr">',
        '<head>',
        '  <meta charset="utf-8">',
        '  <meta name="viewport" content="width=device-width, initial-scale=1">',
        f'  <title>{escape(article["title"])} — Bellwater Letters</title>',
        '  <link rel="stylesheet" href="style.css">',
        '  <script src="browser.js" defer></script>',
        '</head>',
        f'<body class="{VARIANTS[variant]}" data-composition="{variant}">',
        '<a class="skip-link" id="skip-link" href="#main-content">Skip to the field notebook</a>',
        '<div class="page">',
        '  <header class="masthead">',
        f'    <p class="edition" {content_attributes("article-publication", ROLES["publication"])}>{escape(article["publication"])}</p>',
        f'    <h1 {content_attributes("article-title", ROLES["title"])}>{escape(article["title"])}</h1>',
        f'    <p class="dek" {content_attributes("article-dek", ROLES["dek"])}>{escape(article["dek"])}</p>',
        f'    <p class="byline" {content_attributes("article-author", ROLES["author"])}>{escape(article["author"])}</p>',
        '  </header>',
        f'  <p class="disclosure" {content_attributes("article-disclosure", ROLES["disclosure"])}>{escape(article["disclosure"])}</p>',
        '  <div class="reading-grid">',
        '    <nav class="chapter-index" aria-labelledby="chapter-index-title">',
        '      <h2 id="chapter-index-title">In this field notebook</h2>',
        '      <ol>',
    ]
    for section in fixture["sections"]:
        lines.append(f'        <li><a id="index-{section["id"]}" data-chapter-link="{section["id"]}" href="#chapter-{section["id"]}">{escape(section["title"])}</a></li>')
    lines.extend([
        '      </ol>',
        f'      <a class="alternative-link" href="{alternate}">{alternate_label}</a>',
        '    </nav>',
        '    <main id="main-content" class="article" tabindex="-1">',
        '      <article aria-labelledby="article-reading-title">',
        f'        <h2 id="article-reading-title" hidden>{escape(article["title"])}</h2>',
    ])
    for section in fixture["sections"]:
        lines.extend([
            f'        <section class="chapter" id="chapter-{section["id"]}" data-chapter="{section["id"]}" tabindex="-1" aria-labelledby="heading-{section["id"]}">',
            f'          <h2 id="heading-{section["id"]}" {content_attributes(f"heading-{section['id']}", ROLES["chapter"])}>{escape(section["title"])}</h2>',
            '          <div class="chapter-copy">',
        ])
        for block in section["blocks"]:
            if block["type"] == "figure":
                lines.extend([
                    '            <figure class="figure" aria-labelledby="chart-title" aria-describedby="chart-caption">',
                    '              <div class="figure-frame">',
                    chart_svg(fixture),
                    '              </div>',
                    '              <figcaption>',
                    f'                <strong id="chart-title" {content_attributes("chart-title", ROLES["chart-title"])}>{escape(fixture["chart"]["title"])}</strong>',
                    f'                <span id="chart-caption" {content_attributes("chart-caption", ROLES["chart-caption"])}>{escape(fixture["chart"]["caption"])}</span>',
                    '              </figcaption>',
                    observation_table(fixture),
                    '            </figure>',
                ])
            elif block["type"] == "quote":
                lines.append(f'            <blockquote {content_attributes(block["id"], ROLES["quote"])}>{escape(block["text"])}</blockquote>')
            else:
                lines.append(f'            <p {content_attributes(block["id"], ROLES["paragraph"])}>{escape(block["text"])}</p>')
                if block.get("notes"):
                    lines.append("            " + note_references(block).strip())
        lines.extend(['          </div>', '        </section>'])
    lines.extend([
        '        <section class="notes-section" id="notes" tabindex="-1" aria-labelledby="notes-title" role="doc-endnotes">',
        '          <h2 id="notes-title">Notes and provenance</h2>',
        '          <ol>',
    ])
    note_blocks = {note: block["id"] for section in fixture["sections"] for block in section["blocks"] for note in block.get("notes", [])}
    for note in fixture["notes"]:
        ref_id = f'note-ref-{note["id"]}-{note_blocks[note["id"]]}'
        lines.extend([
            f'            <li id="note-{note["id"]}" tabindex="-1" role="doc-endnote" value="{note["number"]}">',
            f'              <span {content_attributes(f"endnote-{note['id']}", ROLES["note"])}>{escape(note["text"])}</span>',
            f'              <a class="return-link" href="#{ref_id}" aria-label="Return to footnote {note["number"]} in the article">Return to text</a>',
            '            </li>',
        ])
    lines.extend([
        '          </ol>',
        '        </section>',
        '      </article>',
        '    </main>',
        '  </div>',
        '  <footer class="page-footer">Original fictional field essay · synthetic data · no remote assets</footer>',
        '</div>',
        '</body>',
        '</html>',
        '',
    ])
    return "\n".join(lines)


def semantic_report(fixture, variant, fixture_bytes=None):
    if variant not in VARIANTS:
        raise ReadingContractError(f"unknown variant: {variant}")
    inventory = source_blocks(fixture)
    first_ref = next(block for section in fixture["sections"] for block in section["blocks"] if block.get("notes"))
    first_note = first_ref["notes"][0]
    fixture_bytes = fixture_bytes if fixture_bytes is not None else normalized_json(fixture).encode("utf-8")
    return {
        "schema_version": 1,
        "generator": GENERATOR,
        "generator_version": VERSION,
        "variant": variant,
        "composition_class": VARIANTS[variant],
        "content_fixture_sha256": sha256_bytes(fixture_bytes),
        "source_content": inventory,
        "source_content_sha256": sha256_bytes(normalized_json(inventory).encode("utf-8")),
        "reading_order": [block["content_id"] for block in inventory],
        "chart_observations": fixture["chart"]["observations"],
        "chapter_targets": [f"chapter-{section['id']}" for section in fixture["sections"]],
        "footnote_targets": [f"note-{note['id']}" for note in fixture["notes"]],
        "interaction_contract": {
            "skip": {"control": "skip-link", "target": "main-content", "focus": "main-content"},
            "chapter": {"control": "index-first-light", "target": "chapter-first-light", "focus": "chapter-first-light"},
            "footnote": {
                "control": f"note-ref-{first_note}-{first_ref['id']}",
                "target": f"note-{first_note}",
                "focus": f"note-{first_note}",
                "return_focus": f"note-ref-{first_note}-{first_ref['id']}",
            },
            "key_activation": ["Tab", "Enter"],
            "space_activates_native_links_without_custom_prevention": True,
        },
        "responsive_chart_contract": {
            "svg_viewbox_width": 860,
            "svg_viewbox_height": 340,
            "time_label_baseline": 292,
            "missing_label_baseline": 322,
            "disturbance_tick_origin_and_max_end": [239, 260],
            "desktop_svg_label_user_units": 20,
            "small_screen_breakpoint_rem": 48,
            "small_screen_scaled_svg_labels": "hidden; the graphical paths remain",
            "same_data_html_alternative": "two synchronized HTML table presentations; small-screen CSS hides the always-visible alternative while details is open to avoid duplicated data",
            "alternative_font_size_rem": 0.875,
            "observable_rows_per_table": 9,
        },
        "structural_signature": {
            "index": "sticky rail" if variant == "paced" else "static stacked index",
            "instrument_limits_columns": 2 if variant == "paced" else 1,
            "second_reading_offset_percent": 16 if variant == "paced" else 0,
            "chapter_spacing": "varied dense and calm" if variant == "paced" else "regular linear chapters",
        },
        "network_required": False,
        "evidence_boundary": "Normalized source semantics only; browser DOM, pixels, keyboard focus and assistive technology require separate observation.",
    }


class DocumentParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids = []
        self.hrefs = []
        self.sources = []
        self.current = None
        self.landmarks = {name: 0 for name in ("main", "article", "nav", "section")}
        self.note_targets = {}
        self.return_hrefs = []
        self.remote_assets = []
        self.body_class = ""
        self.focusable_targets = set()

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag in self.landmarks:
            self.landmarks[tag] += 1
        if tag == "body":
            self.body_class = attributes.get("class", "")
        element_id = attributes.get("id")
        if element_id:
            self.ids.append(element_id)
            if attributes.get("tabindex") == "-1":
                self.focusable_targets.add(element_id)
        href = attributes.get("href")
        if href:
            self.hrefs.append(href)
            if "return-link" in attributes.get("class", "").split():
                self.return_hrefs.append(href)
        if attributes.get("role") == "doc-noteref":
            self.note_targets[element_id] = href
        if attributes.get("data-source-content") == "true":
            if self.current is not None:
                raise ReadingContractError("nested source-content nodes are not permitted")
            self.current = {
                "content_id": attributes.get("data-content-id"),
                "role": attributes.get("data-semantic-role"),
                "parts": [],
            }
        for name in ("src", "href"):
            value = attributes.get(name, "")
            if re.match(r"(?:https?:)?//", value) or value.startswith("data:"):
                self.remote_assets.append(value)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if self.current is None:
            return
        # Source nodes contain only text in the generated documents.
        source_tags = {"h1", "h2", "p", "blockquote", "strong", "span", "desc"}
        if tag in source_tags:
            current = self.current
            self.current = None
            self.sources.append({
                "content_id": current["content_id"],
                "role": current["role"],
                "text": "".join(current["parts"]),
            })

    def handle_data(self, data):
        if self.current is not None:
            self.current["parts"].append(data)


def inspect_html(html_text, fixture, variant):
    parser = DocumentParser()
    parser.feed(html_text)
    parser.close()
    if parser.current is not None:
        raise ReadingContractError("unclosed source-content node")
    if len(parser.ids) != len(set(parser.ids)):
        raise ReadingContractError("duplicate element IDs")
    expected = source_blocks(fixture)
    if parser.sources != expected:
        raise ReadingContractError("visible/accessibility source order, roles or copy differ from the canonical fixture")
    if parser.body_class != VARIANTS.get(variant):
        raise ReadingContractError("composition class differs from the selected variant")
    for landmark, minimum in (("main", 1), ("article", 1), ("nav", 1), ("section", 5)):
        if parser.landmarks[landmark] < minimum:
            raise ReadingContractError(f"missing semantic landmark: {landmark}")
    ids = set(parser.ids)
    for href in parser.hrefs:
        if href.startswith("#") and href[1:] not in ids:
            raise ReadingContractError(f"broken fragment target: {href}")
    for note in fixture["notes"]:
        target = f"#note-{note['id']}"
        matching = [ref for ref, href in parser.note_targets.items() if href == target]
        if len(matching) != 1:
            raise ReadingContractError(f"footnote {note['id']} must have exactly one source reference")
        if note["id"] and f"note-{note['id']}" not in parser.focusable_targets:
            raise ReadingContractError(f"endnote target is not programmatically focusable: {note['id']}")
        if target not in parser.hrefs:
            raise ReadingContractError(f"missing note reference: {target}")
    for section in fixture["sections"]:
        target = f"chapter-{section['id']}"
        if target not in parser.focusable_targets:
            raise ReadingContractError(f"chapter target is not programmatically focusable: {target}")
        if f"#{target}" not in parser.hrefs:
            raise ReadingContractError(f"missing chapter anchor: {target}")
    if parser.remote_assets:
        raise ReadingContractError(f"remote or embedded external assets found: {parser.remote_assets}")
    if len(parser.return_hrefs) != len(fixture["notes"]):
        raise ReadingContractError("every endnote needs its own return link")
    for href in parser.return_hrefs:
        if href[1:] not in parser.note_targets:
            raise ReadingContractError(f"return link does not restore its originating note reference: {href}")
    return {
        "source_content": parser.sources,
        "reading_order": [item["content_id"] for item in parser.sources],
        "chapter_targets": [f"chapter-{section['id']}" for section in fixture["sections"]],
        "footnote_targets": [f"note-{note['id']}" for note in fixture["notes"]],
        "ids": parser.ids,
        "landmarks": parser.landmarks,
    }


def assert_structural_alternatives(primary, alternative):
    if primary["source_content"] != alternative["source_content"]:
        raise ReadingContractError("alternative changed semantic content or roles")
    if primary["reading_order"] != alternative["reading_order"]:
        raise ReadingContractError("alternative changed canonical source reading order")
    if primary["structural_signature"] == alternative["structural_signature"]:
        raise ReadingContractError("non-structural alternative: pacing and composition signatures must differ")


def load_fixture(path):
    raw = Path(path).read_bytes()
    return json.loads(raw.decode("utf-8")), raw


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--variant", choices=sorted(VARIANTS), default="paced")
    parser.add_argument("--report", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    fixture, raw = load_fixture(args.fixture)
    if args.report:
        result = normalized_json(semantic_report(fixture, args.variant, raw))
    else:
        result = render_html(fixture, args.variant)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(result, encoding="utf-8", newline="\n")
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
