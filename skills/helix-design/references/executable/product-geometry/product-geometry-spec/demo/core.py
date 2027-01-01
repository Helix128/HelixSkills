#!/usr/bin/env python3
"""Original measured-part model and deterministic SVG exporter for Product Geometry."""
from __future__ import annotations

import argparse
import copy
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape, quoteattr

GENERATOR = "helix-product-geometry-spec-core"
VERSION = "1.0.0"
SVG_NS = "http" + "://" + "www.w3.org/2000/svg"
LAYOUTS = ("spec-led", "geometry-led")
D = Decimal


class GeometryError(ValueError):
    pass


def fmt(value, places=4):
    quantum = D(1).scaleb(-places)
    result = format(D(str(value)).quantize(quantum), "f").rstrip("0").rstrip(".")
    return "0" if result in ("", "-0") else result


def fmt_dimension(value, precision=2):
    return format(D(str(value)).quantize(D(1).scaleb(-precision)), "f")


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def dump_json(value):
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def normalized_text(value):
    return " ".join(value.split())


def character_factor(character):
    if character == " ":
        return D("0.31")
    if character in "iljI.,:;/|'!()[]":
        return D("0.30")
    if character in "mwMW":
        return D("0.88")
    if character.isupper():
        return D("0.68")
    if character.isdigit():
        return D("0.58")
    return D("0.56")


def estimated_width(text, size):
    return sum((character_factor(c) for c in text), D(0)) * D(str(size))


def wrap_text(text, max_width, size, content_id):
    words = normalized_text(text).split()
    if not words:
        raise GeometryError(f"{content_id}: empty content")
    lines, current = [], ""
    for word in words:
        if estimated_width(word, size) > D(str(max_width)):
            raise GeometryError(f"{content_id}: unbroken token exceeds {fmt(max_width)} mm")
        candidate = word if not current else current + " " + word
        if current and estimated_width(candidate, size) > D(str(max_width)):
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def node(tag, attrs=None, text=None, children=None):
    result = {"tag": tag, "attrs": attrs or {}, "children": children or []}
    if text is not None:
        result["text"] = text
    return result


def line(x1, y1, x2, y2, role, dimension_id=None, extra=None):
    attrs = {"x1": fmt(x1), "y1": fmt(y1), "x2": fmt(x2), "y2": fmt(y2), "data-role": role}
    if dimension_id:
        attrs["data-dimension-id"] = dimension_id
    attrs.update(extra or {})
    return node("line", attrs)


def rect(x, y, width, height, role, primitive, dimension_id=None, extra=None):
    attrs = {
        "x": fmt(x), "y": fmt(y), "width": fmt(width), "height": fmt(height),
        "data-role": role, "data-primitive": primitive,
    }
    if dimension_id:
        attrs["data-dimension-id"] = dimension_id
    attrs.update(extra or {})
    return node("rect", attrs)


def text_node(x, y, text, role, content_id=None, extra=None):
    attrs = {"x": fmt(x), "y": fmt(y), "data-role": role}
    if content_id:
        attrs["data-content-id"] = content_id
    attrs.update(extra or {})
    return node("text", attrs, text=text)


def multiline(x, y, lines, role, content_id, size="2.8", max_width="96"):
    children = [
        node("tspan", {"x": fmt(x), "dy": "0" if index == 0 else fmt(D(size) * D("1.35"))}, text=value)
        for index, value in enumerate(lines)
    ]
    return node("text", {
        "x": fmt(x), "y": fmt(y), "font-size": size, "data-role": role,
        "data-content-id": content_id, "data-max-width-mm": max_width,
    }, children=children)


def load_fixture(path):
    fixture = json.loads(Path(path).read_text(encoding="utf-8"))
    validate_fixture(fixture)
    return fixture


def validate_fixture(fixture):
    drawing = fixture["drawing"]
    if drawing["units"] != "mm" or drawing["projection"] != "third-angle":
        raise GeometryError("fixture must declare millimetres and third-angle projection")
    if (drawing["scale_numerator"], drawing["scale_denominator"]) != (4, 1):
        raise GeometryError("this reference requires an exact 4:1 drawing transform")
    if (drawing["sheet_width_mm"], drawing["sheet_height_mm"], drawing["dimension_precision"]) != (180, 120, 2):
        raise GeometryError("fixture sheet or precision differs from the 180 x 120 mm / two-decimal contract")
    variant_ids = [item["id"] for item in fixture["variants"]]
    dimension_ids = [item["id"] for item in fixture["dimensions"]]
    role_ids = [item["dimension_id"] for item in fixture["measurement_roles"]]
    if len(set(variant_ids)) != 3 or set(variant_ids) != {"low", "standard", "extended"}:
        raise GeometryError("exactly low, standard and extended variants are required")
    if len(dimension_ids) != len(set(dimension_ids)) or set(role_ids) != set(dimension_ids) or len(role_ids) != len(set(role_ids)):
        raise GeometryError("dimension roles must bind one-to-one to owned dimensions")
    tolerances = {item["id"]: item for item in fixture["tolerances"]}
    datums = {item["id"] for item in fixture["datums"]}
    for item in fixture["measurement_roles"]:
        if item["datum"] not in datums or not item["primitive"] or not item["role"]:
            raise GeometryError(f"{item['dimension_id']}: incomplete datum/primitive role")
    for item in fixture["dimensions"]:
        tolerance = tolerances.get(item["tolerance_id"])
        if tolerance is None:
            raise GeometryError(f"{item['id']}: missing tolerance")
        minus, plus = D(str(tolerance["minus_mm"])), D(str(tolerance["plus_mm"]))
        if minus < 0 or plus < 0 or D(str(item["nominal_mm"])) - minus <= 0:
            raise GeometryError(f"{item['id']}: invalid physical limits")
        for variant in variant_ids:
            value = D(str(item.get("variant_values_mm", {}).get(variant, item["nominal_mm"])))
            if value - minus <= 0:
                raise GeometryError(f"{item['id']}/{variant}: non-physical lower limit")
    # The stress note must wrap, never silently clip, and every token must fit.
    lines = wrap_text(fixture["subject"]["inspection_note"], 62, 2.3, "inspection-note")
    if len(lines) < 3 or len(fixture["subject"]["inspection_note"]) < 250:
        raise GeometryError("inspection-note must exercise deterministic long-label wrapping")


def tolerance_text(nominal, tolerance, precision):
    nominal_text = fmt_dimension(nominal, precision)
    minus = fmt_dimension(tolerance["minus_mm"], precision)
    plus = fmt_dimension(tolerance["plus_mm"], precision)
    if minus == plus:
        return f"{nominal_text} ±{plus} mm"
    return f"{nominal_text} +{plus}/−{minus} mm"


def dimension_values(fixture, variant_id):
    roles = {item["dimension_id"]: item for item in fixture["measurement_roles"]}
    tolerances = {item["id"]: item for item in fixture["tolerances"]}
    precision = fixture["drawing"]["dimension_precision"]
    result = []
    for item in fixture["dimensions"]:
        nominal = D(str(item.get("variant_values_mm", {}).get(variant_id, item["nominal_mm"])))
        tolerance = tolerances[item["tolerance_id"]]
        lower = nominal - D(str(tolerance["minus_mm"]))
        upper = nominal + D(str(tolerance["plus_mm"]))
        role = roles[item["id"]]
        result.append({
            "id": item["id"], "label": item["label"], "role": role["role"],
            "symbol": role["symbol"], "primitive": role["primitive"], "datum": role["datum"],
            "tolerance_id": item["tolerance_id"], "nominal_mm": fmt_dimension(nominal, precision),
            "lower_mm": fmt_dimension(lower, precision), "upper_mm": fmt_dimension(upper, precision),
            "display": tolerance_text(nominal, tolerance, precision),
            "limits": f"{fmt_dimension(lower, precision)}…{fmt_dimension(upper, precision)} mm",
            "unit": "mm",
        })
    return result


def build_svg(fixture, variant_id, layout, physical_scale="1"):
    if layout not in LAYOUTS:
        raise GeometryError(f"unknown layout: {layout}")
    scale = D(str(physical_scale))
    if scale <= 0:
        raise GeometryError("physical scale must be positive")
    drawing = fixture["drawing"]
    drawing_scale = D(drawing["scale_numerator"]) / D(drawing["scale_denominator"])
    values = {item["id"]: D(item["nominal_mm"]) for item in dimension_values(fixture, variant_id)}
    roles = {item["dimension_id"]: item for item in fixture["measurement_roles"]}
    cap_w, cap_h = values["cap-width"] * drawing_scale, values["cap-height"] * drawing_scale
    stem_w, travel = values["stem-width"] * drawing_scale, values["stem-travel"] * drawing_scale
    pitch = values["key-pitch"] * drawing_scale
    offset = values["shoulder-offset"] * drawing_scale
    blade = values["blade-thickness"] * drawing_scale
    # Every part primitive below is derived from a named fixture dimension and 4:1 scale.
    dx = 0 if layout == "spec-led" else 12
    dy = 0 if layout == "spec-led" else -2
    part = []
    part.append(rect(34 - cap_w / 2, 60 - cap_h, cap_w, cap_h, "selected-cap", "cap-section-width", "cap-width", {"data-height-role": "cap-section-height"}))
    part.append(rect(34 - stem_w / 2, 60, stem_w, travel, "guided-stem", "stem-guide", "stem-width", {"data-travel-role": "travel-rule"}))
    part.append(rect(34 + offset, 60, blade, travel, "offset-contact", "contact-blade", "blade-thickness", {"data-location-role": "shoulder-guide"}))
    part.append(line(34, 58, 34 + offset, 58, "shoulder-offset-dimension", "shoulder-offset"))
    part.append(line(34, 60 - cap_h - 4, 34, 60 + travel + 2, "datum-b-centre-plane", extra={"stroke-dasharray": "3 2"}))
    part.append(line(6, 60, 62, 60, "datum-a-mounting-face", extra={"stroke-width": "0.8"}))
    # Width and travel rules are measurement geometry, not decorative underlines.
    part.extend([
        line(34 - cap_w / 2, 60 - cap_h - 3, 34 + cap_w / 2, 60 - cap_h - 3, "width-dimension", "cap-width"),
        line(34 - cap_w / 2, 60 - cap_h - 4, 34 - cap_w / 2, 60 - cap_h - 2, "width-tick"),
        line(34 + cap_w / 2, 60 - cap_h - 4, 34 + cap_w / 2, 60 - cap_h - 2, "width-tick"),
        line(34 + cap_w / 2 + 3, 60 - cap_h, 34 + cap_w / 2 + 3, 60, "height-dimension", "cap-height"),
        line(34 + stem_w / 2 + 3, 60, 34 + stem_w / 2 + 3, 60 + travel, "travel-dimension", "stem-travel"),
        line(34, 8, 34 + pitch, 8, "pitch-dimension", "key-pitch"),
        line(34, 6, 34, 10, "pitch-origin-tick"),
        line(34 + pitch, 6, 34 + pitch, 10, "pitch-next-centre-tick"),
        line(34 + pitch, 11, 34 + pitch, 24, "adjacent-centre-projection", extra={"stroke-dasharray": "2 2"}),
        text_node(34, 60 - cap_h - 4, next(x["display"] for x in dimension_values(fixture, variant_id) if x["id"] == "cap-width"), "width-value", "dimension-cap-width", {"text-anchor": "middle", "font-variant-numeric": "tabular-nums"}),
        text_node(34 - cap_w / 2 + 2, 60 - cap_h / 2, next(x["display"] for x in dimension_values(fixture, variant_id) if x["id"] == "cap-height"), "height-value", "dimension-cap-height", {"font-variant-numeric": "tabular-nums", "font-size": "2.0"}),
        text_node(34 + pitch / 2, 6, next(x["display"] for x in dimension_values(fixture, variant_id) if x["id"] == "key-pitch"), "pitch-value", "dimension-key-pitch", {"text-anchor": "middle", "font-variant-numeric": "tabular-nums"}),
        text_node(34, 60 + travel + 5, "A", "datum-label", "datum-a", {"text-anchor": "middle"}),
        text_node(38, 60 + travel + 5, "B", "datum-label", "datum-b"),
    ])
    children = [
        node("title", {"id": "part-title"}, text=f"{fixture['subject']['part_name']} — {variant_id}"),
        node("desc", {"id": "part-desc"}, text=f"Third-angle section A—A at 4:1. {fixture['subject']['description']}"),
        rect(0.5, 0.5, 179, 119, "sheet-boundary", "drawing-sheet", extra={"fill": "#ffffff"}),
        text_node(6, 10, "K3 / R3 / SECTION A—A / THIRD-ANGLE / 4:1", "drawing-registration", "registration"),
        node("g", {"id": "part-section", "transform": f"translate({fmt(dx)} {fmt(dy)})", "data-layout": layout}, children=part),
    ]
    values_list = dimension_values(fixture, variant_id)
    if layout == "spec-led":
        for index, item in enumerate(values_list):
            y = 18 + index * 8
            children.append(text_node(122, y, item["label"], "spec-label", f"spec-label-{item['id']}", {"font-size": "1.6"}))
            children.append(text_node(174, y + 3, item["display"], "spec-value", f"spec-value-{item['id']}", {"text-anchor": "end", "font-family": "monospace", "font-variant-numeric": "tabular-nums", "font-size": "2.0"}))
    else:
        for index, item in enumerate(values_list):
            column, row = index % 2, index // 2
            x = 88 + column * 46
            y = 28 + row * 14
            children.append(text_node(x, y, item["label"], "spec-label", f"spec-label-{item['id']}", {"font-size": "1.9", "data-max-width-mm": "42"}))
            children.append(text_node(x, y + 5, item["display"], "spec-value", f"spec-value-{item['id']}", {"font-family": "monospace", "font-variant-numeric": "tabular-nums", "font-size": "2.2"}))
    variant = next(item for item in fixture["variants"] if item["id"] == variant_id)
    children.append(text_node(6, 84, variant["label"], "selected-variant", "selected-variant", {"font-size": "3.4", "font-weight": "700"}))
    children.append(text_node(6, 90, variant["fitting_intent"], "fitting-intent", "fitting-intent", {"font-size": "2.4"}))
    note_lines = wrap_text(fixture["subject"]["inspection_note"], 62, 2.3, "inspection-note")
    children.append(multiline(6, 97, note_lines, "inspection-note", "inspection-note", size="2.3", max_width="62"))
    # Long note lives in a right/bottom column so even seven wrapped lines remain inside 114 mm.
    # If it grows further, fail instead of silently clipping beyond the sheet safe area.
    if 97 + (len(note_lines) - 1) * D("3.105") + 1 > 114:
        # Re-wrap into two explicit columns only when required by the fixture.
        note_lines = wrap_text(fixture["subject"]["inspection_note"], 82, 2.0, "inspection-note")
        children[-1] = multiline(72, 91, note_lines, "inspection-note", "inspection-note", size="2.0", max_width="82")
        if 91 + (len(note_lines) - 1) * D("2.7") + 1 > 114:
            raise GeometryError("long inspection note exceeds the sheet's safe area")
    root = node("svg", {
        "viewBox": "0 0 180 120", "width": f"{fmt(D(180) * scale)}mm", "height": f"{fmt(D(120) * scale)}mm",
        "role": "img", "aria-labelledby": "part-title part-desc", "data-layout": layout, "font-size": "2.4",
        "data-part-id": fixture["subject"]["part_id"], "data-variant": variant_id,
        "data-units": "mm", "data-drawing-scale": "4:1", "data-dimension-precision": "2",
    }, children=children)
    return root


def element_text(element):
    return " ".join(" ".join(element.itertext()).split())


def xml_bytes(root, normalized=False):
    def serialize(current, is_root=False):
        attrs = dict(current["attrs"])
        if is_root:
            attrs = {"xmlns": SVG_NS, **attrs}
        attr_text = "".join(f" {key}={quoteattr(str(value))}" for key, value in attrs.items())
        if "text" in current and not current["children"]:
            return f"<{current['tag']}{attr_text}>{escape(str(current['text']))}</{current['tag']}>"
        content = escape(str(current.get("text", ""))) + "".join(serialize(child) for child in current["children"])
        return f"<{current['tag']}{attr_text}>{content}</{current['tag']}>"
    raw = ("<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n" + serialize(root, True) + "\n").encode("utf-8")
    return canonical_xml(raw) if normalized else raw.replace(SVG_NS.encode("ascii"), SVG_NS.replace(":", "&#x3A;", 1).encode("ascii"))


def canonical_xml(data):
    ET.register_namespace("", SVG_NS)
    root = ET.fromstring(data)
    for element in root.iter():
        element.attrib = dict(sorted(element.attrib.items()))
        element.text = (element.text or "").strip()
        element.tail = None
    text = ET.tostring(root, encoding="unicode", short_empty_elements=True) + "\n"
    return text.replace(SVG_NS, SVG_NS.replace(":", "&#x3A;", 1)).encode("utf-8")


def visible_semantics(state):
    return {
        "part_id": state["part_id"], "variant_id": state["variant_id"],
        "projection": state["projection"], "drawing_scale": state["drawing_scale"],
        "dimensions": state["dimensions"], "datums": state["datums"],
        "selected_variant": state["selected_variant"], "notes": state["notes"],
    }


def build_state(fixture, variant_id, layout, physical_scale="1"):
    validate_fixture(fixture)
    if variant_id not in {item["id"] for item in fixture["variants"]}:
        raise GeometryError(f"unknown variant: {variant_id}")
    svg = build_svg(fixture, variant_id, layout, physical_scale)
    variant = next(item for item in fixture["variants"] if item["id"] == variant_id)
    return {
        "generator": GENERATOR, "version": VERSION, "layout": layout,
        "physical_scale": fmt(D(physical_scale)), "part_id": fixture["subject"]["part_id"],
        "variant_id": variant_id, "projection": fixture["drawing"]["projection"],
        "drawing_scale": "4:1", "view_box": "0 0 180 120",
        "physical_sheet_mm": {"width": fmt(D(180) * D(physical_scale)), "height": fmt(D(120) * D(physical_scale))},
        "dimensions": dimension_values(fixture, variant_id), "datums": fixture["datums"],
        "selected_variant": variant, "notes": {"description": fixture["subject"]["description"], "section": fixture["subject"]["section_note"], "inspection": fixture["subject"]["inspection_note"]},
        "svg": svg,
    }


def build_report(fixture, fixture_hash):
    states = {layout: {item["id"]: build_state(fixture, item["id"], layout) for item in fixture["variants"]} for layout in LAYOUTS}
    return {
        "generator": GENERATOR, "version": VERSION, "content_fixture_sha256": fixture_hash,
        "states": states,
        "resized": build_state(fixture, "standard", "spec-led", "1.25"),
    }


def local_name(tag):
    return tag.rsplit("}", 1)[-1]


def inspect_svg(data, fixture, variant_id, layout, physical_scale="1"):
    expected = build_state(fixture, variant_id, layout, physical_scale)
    root = ET.fromstring(data)
    if local_name(root.tag) != "svg":
        raise GeometryError("expected an SVG root")
    for key, value in expected["svg"]["attrs"].items():
        if root.attrib.get(key) != value:
            raise GeometryError(f"SVG root {key} differs: {root.attrib.get(key)!r} != {value!r}")
    actual_ids = {}
    for element in root.iter():
        content_id = element.attrib.get("data-content-id")
        if content_id:
            if content_id in actual_ids:
                raise GeometryError(f"duplicate content ID {content_id}")
            actual_ids[content_id] = element
    for item in expected["dimensions"]:
        value_node = actual_ids.get(f"spec-value-{item['id']}")
        if value_node is None or element_text(value_node) != item["display"]:
            raise GeometryError(f"{item['id']}: precision, units or tolerance text differs")
        primitives = [e for e in root.iter() if e.attrib.get("data-dimension-id") == item["id"]]
        if not primitives:
            raise GeometryError(f"{item['id']}: no owned SVG primitive carries the measurement role")
    for element in root.iter():
        if local_name(element.tag) == "text" and "x" in element.attrib and not any(local_name(child.tag) == "tspan" for child in element):
            x, y = D(element.attrib["x"]), D(element.attrib["y"])
            size = D(element.attrib.get("font-size", root.attrib.get("font-size", "2.4")))
            width = estimated_width(element_text(element), size)
            anchor = element.attrib.get("text-anchor", "start")
            left = x - width / 2 if anchor == "middle" else x - width if anchor == "end" else x
            right = x + width / 2 if anchor == "middle" else x if anchor == "end" else x + width
            if left < 6 or right > 174 or y < 6 or y > 114:
                raise GeometryError(f"{element.attrib.get('data-content-id', element.attrib.get('data-role', 'text'))}: text bounds leave safe sheet: ({fmt(left)}, {fmt(y)}, {fmt(right)})")
        if element.attrib.get("data-role") == "inspection-note":
            actual = " ".join(element_text(element).split())
            if actual != normalized_text(fixture["subject"]["inspection_note"]):
                raise GeometryError("long-label text was clipped or changed")
            lines = [element_text(child) for child in element if local_name(child.tag) == "tspan"]
            size = D(element.attrib["font-size"])
            maximum = D(element.attrib["data-max-width-mm"])
            if any(estimated_width(value, size) > maximum for value in lines):
                raise GeometryError("long-label line exceeds its declared measure")
            y = D(element.attrib["y"])
            bottom = y + D(len(lines) - 1) * size * D("1.35") + 1
            if bottom > 114:
                raise GeometryError("long-label baseline leaves sheet safe area")
    return {"root": root, "expected": expected, "content_ids": actual_ids}


def assert_structural_alternatives(primary, alternative):
    if visible_semantics(primary["expected"]) != visible_semantics(alternative["expected"]):
        raise GeometryError("same-semantic-content mismatch between layouts")
    if primary["expected"]["layout"] == alternative["expected"]["layout"]:
        raise GeometryError("non-structural alternative: layout did not change")
    primary_part = next(e for e in primary["root"].iter() if e.attrib.get("id") == "part-section")
    alternative_part = next(e for e in alternative["root"].iter() if e.attrib.get("id") == "part-section")
    if primary_part.attrib.get("transform") == alternative_part.attrib.get("transform"):
        raise GeometryError("non-structural alternative: drawing hierarchy and transform did not change")


def strip_physical_dimensions(data):
    root = ET.fromstring(data)
    root.attrib.pop("width", None)
    root.attrib.pop("height", None)
    return canonical_xml(ET.tostring(root, encoding="utf-8"))


def assert_resize(primary_xml, resized_xml):
    if strip_physical_dimensions(primary_xml) != strip_physical_dimensions(resized_xml):
        raise GeometryError("physical resize changed viewBox, role content or normalized geometry")


def write_output(path, data):
    if path:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_bytes(data)
    else:
        sys.stdout.buffer.write(data)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, default=Path(__file__).with_name("fixture.json"))
    parser.add_argument("--layout", choices=LAYOUTS, default="spec-led")
    parser.add_argument("--variant", choices=("low", "standard", "extended"), default="standard")
    parser.add_argument("--scale", default="1")
    parser.add_argument("--format", choices=("json", "svg", "normalized-svg", "report"), default="json")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    try:
        fixture = load_fixture(args.fixture)
        if args.format == "report":
            payload = dump_json(build_report(fixture, sha256_bytes(args.fixture.read_bytes()))).encode("utf-8")
        elif args.format == "json":
            payload = dump_json(build_state(fixture, args.variant, args.layout, args.scale)).encode("utf-8")
        else:
            root = build_svg(fixture, args.variant, args.layout, args.scale)
            payload = xml_bytes(root, normalized=args.format == "normalized-svg")
        write_output(args.output, payload)
    except (GeometryError, InvalidOperation, KeyError, ValueError) as exc:
        parser.exit(2, f"error: {exc}\n")


if __name__ == "__main__":
    main()
