#!/usr/bin/env python3
"""Deterministic K3 instrument model shared by headless exports and native Tk."""
from __future__ import annotations

import argparse
import copy
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape, quoteattr

GENERATOR = "helix-product-geometry-instrument-core"
VERSION = "1.0.0"
SVG_NS = "http" + "://" + "www.w3.org/2000/svg"
LAYOUTS = ("waveform-first", "number-first")
D = Decimal
CANONICAL_WIDTH = D(120)
CANONICAL_HEIGHT = D(48)


class GeometryError(ValueError):
    pass


def fmt(value, places=4):
    quantum = D(1).scaleb(-places)
    text = format(D(str(value)).quantize(quantum), "f").rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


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
            raise GeometryError(f"{content_id}: unbroken token exceeds {fmt(max_width)} units")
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


def text_node(x, y, value, role, content_id=None, extra=None):
    attrs = {"x": fmt(x), "y": fmt(y), "data-role": role}
    if content_id:
        attrs["data-content-id"] = content_id
    attrs.update(extra or {})
    return node("text", attrs, text=value)


def line(x1, y1, x2, y2, role, extra=None):
    attrs = {"x1": fmt(x1), "y1": fmt(y1), "x2": fmt(x2), "y2": fmt(y2), "data-role": role}
    attrs.update(extra or {})
    return node("line", attrs)


def rect(x, y, width, height, role, extra=None):
    attrs = {"x": fmt(x), "y": fmt(y), "width": fmt(width), "height": fmt(height), "data-role": role}
    attrs.update(extra or {})
    return node("rect", attrs)


def multiline(x, y, lines, role, content_id, size="2", max_width="168"):
    children = [node("tspan", {"x": fmt(x), "dy": "0" if index == 0 else fmt(D(size) * D("1.3"))}, text=value) for index, value in enumerate(lines)]
    return node("text", {"x": fmt(x), "y": fmt(y), "font-size": size, "data-role": role, "data-content-id": content_id, "data-max-width": max_width}, children=children)


def load_fixture(path):
    fixture = json.loads(Path(path).read_text(encoding="utf-8"))
    validate_fixture(fixture)
    return fixture


def samples(fixture):
    interval = fixture["acquisition"]["sample_interval_us"]
    return [{"index": index, "time_us": index * interval, "voltage_mv": mv, "state": sample_state(fixture, mv)} for index, mv in enumerate(fixture["samples_mv"])]


def sample_state(fixture, mv):
    if mv <= fixture["acquisition"]["low_threshold_mv"]:
        return "low"
    if mv >= fixture["acquisition"]["high_threshold_mv"]:
        return "high"
    return "transition"


def validate_fixture(fixture):
    acquisition = fixture["acquisition"]
    if acquisition["time_unit"] != "us" or acquisition["voltage_unit"] != "mV":
        raise GeometryError("acquisition units must remain us and mV")
    if acquisition["sample_interval_us"] != 250 or acquisition["time_precision_ms"] != 2 or acquisition["voltage_precision_mv"] != 0:
        raise GeometryError("acquisition precision/interval differs from 250 us, two-decimal ms and integer mV")
    if acquisition["initial_window_samples"] != 16 or acquisition["zoomed_window_samples"] != 8:
        raise GeometryError("zoom contract requires exact 16-to-8 sample windows")
    if not 0 < acquisition["low_threshold_mv"] < acquisition["high_threshold_mv"] <= acquisition["supply_mv"]:
        raise GeometryError("thresholds must be ordered within supply")
    values = fixture["samples_mv"]
    if len(values) != 33 or any(type(value) is not int or not 0 <= value <= acquisition["supply_mv"] for value in values):
        raise GeometryError("exactly 33 integer millivolt samples within supply are required")
    if len({item["index"] for item in samples(fixture)}) != 33:
        raise GeometryError("sample indices must be unique")
    role_ids = [item["id"] for item in fixture["measurement_roles"]]
    if len(role_ids) != 5 or set(role_ids) != {"sample-trace", "selection-cursor", "high-threshold", "low-threshold", "sample-state"}:
        raise GeometryError("five measurement roles are required without substitution")
    if not any(item["state"] == "transition" for item in samples(fixture)):
        raise GeometryError("stress fixture must include a between-threshold transition sample")
    note_lines = wrap_text(fixture["instrument"]["inspection_note"], 168, 2, "inspection-note")
    if len(fixture["instrument"]["inspection_note"]) < 250 or len(note_lines) < 2:
        raise GeometryError("inspection note must exercise long-label wrapping")
    if not 0 <= acquisition["initial_selected_index"] < len(values):
        raise GeometryError("initial selected sample is outside acquisition")


def canonical_geometry(fixture):
    acquisition = fixture["acquisition"]
    last = D(len(fixture["samples_mv"]) - 1)
    supply = D(acquisition["supply_mv"])
    points = []
    for sample in samples(fixture):
        x = D(sample["index"]) * CANONICAL_WIDTH / last
        y = CANONICAL_HEIGHT - D(sample["voltage_mv"]) * CANONICAL_HEIGHT / supply
        points.append({"sample_index": sample["index"], "x": fmt(x), "y": fmt(y), "time_us": sample["time_us"], "voltage_mv": sample["voltage_mv"]})
    path = " ".join(("M" if index == 0 else "L") + point["x"] + " " + point["y"] for index, point in enumerate(points))
    return {
        "coordinate_units": "canonical-waveform-units", "width": "120", "height": "48",
        "path": path, "points": points,
        "high_threshold_y": fmt(CANONICAL_HEIGHT - D(acquisition["high_threshold_mv"]) * CANONICAL_HEIGHT / supply),
        "low_threshold_y": fmt(CANONICAL_HEIGHT - D(acquisition["low_threshold_mv"]) * CANONICAL_HEIGHT / supply),
    }


def format_reading(sample):
    return {"time_ms": format(D(sample["time_us"]) / D(1000), ".2f"), "voltage_mv": str(sample["voltage_mv"]), "state": sample["state"]}


class InstrumentModel:
    """Selection/zoom/layout state; fixture samples and canonical geometry are immutable inputs."""
    def __init__(self, fixture, layout="waveform-first"):
        validate_fixture(fixture)
        if layout not in LAYOUTS:
            raise GeometryError(f"unknown layout {layout}")
        self.fixture = fixture
        self.samples = samples(fixture)
        self.canonical = canonical_geometry(fixture)
        self.layout = layout
        self.selected_index = fixture["acquisition"]["initial_selected_index"]
        self.start_index = 0
        self.window_samples = fixture["acquisition"]["initial_window_samples"]

    def _clamp_start(self, start):
        maximum = len(self.samples) - self.window_samples
        return max(0, min(int(start), maximum))

    def select_sample(self, index):
        if type(index) is not int or not 0 <= index < len(self.samples):
            raise GeometryError("selected sample index is outside acquisition")
        self.selected_index = index
        if index < self.start_index:
            self.start_index = index
        elif index >= self.start_index + self.window_samples:
            self.start_index = index - self.window_samples + 1
        self.start_index = self._clamp_start(self.start_index)
        return self

    def next_sample(self):
        return self.select_sample(min(len(self.samples) - 1, self.selected_index + 1))

    def previous_sample(self):
        return self.select_sample(max(0, self.selected_index - 1))

    def zoom_in(self):
        self.window_samples = self.fixture["acquisition"]["zoomed_window_samples"]
        self.start_index = self._clamp_start(self.selected_index - self.window_samples // 2)
        return self

    def zoom_out(self):
        self.window_samples = self.fixture["acquisition"]["initial_window_samples"]
        self.start_index = self._clamp_start(self.selected_index - self.window_samples // 2)
        return self

    def set_layout(self, layout):
        if layout not in LAYOUTS:
            raise GeometryError(f"unknown layout {layout}")
        self.layout = layout
        return self

    def view_transform_exact(self):
        last = D(len(self.samples) - 1)
        # Sample-cell domains make 16 -> 8 windows an exact two-times spatial scale.
        scale = last / D(self.window_samples)
        translate = -D(self.start_index) * CANONICAL_WIDTH / last * scale
        return scale, translate

    def view_transform(self):
        scale, translate = self.view_transform_exact()
        return {"scale_x": fmt(scale), "translate_x": fmt(translate)}

    def snapshot_without_svg(self):
        sample = self.samples[self.selected_index]
        return {"zoom_percent": fmt(D(self.fixture["acquisition"]["initial_window_samples"]) * 100 / D(self.window_samples)), "selected_sample": dict(sample, reading=format_reading(sample))}

    def snapshot(self, event="initial"):
        sample = self.samples[self.selected_index]
        transform = self.view_transform()
        visible = list(range(self.start_index, self.start_index + self.window_samples))
        return {
            "generator": GENERATOR, "version": VERSION, "layout": self.layout, "event": event,
            "selected_index": self.selected_index, "selected_sample": dict(sample, reading=format_reading(sample)),
            "start_index": self.start_index, "window_samples": self.window_samples,
            "zoom_percent": fmt(D(self.fixture["acquisition"]["initial_window_samples"]) * 100 / D(self.window_samples)),
            "visible_sample_indices": visible, "view_transform": transform,
            "canonical_waveform": self.canonical, "measurement_roles": self.fixture["measurement_roles"],
            "instrument": self.fixture["instrument"], "acquisition": self.fixture["acquisition"],
            "svg": build_svg(self.fixture, self),
        }


def waveform_group(model, origin_x, origin_y):
    state = model.snapshot_without_svg()
    transform = model.view_transform()
    selected = model.samples[model.selected_index]
    point = model.canonical["points"][model.selected_index]
    scale_x, translate_x = model.view_transform_exact()
    cursor_x = D(point["x"]) * scale_x + translate_x
    cursor_y = D(point["y"])
    inner = [
        node("polyline", {"points": " ".join(point["x"] + "," + point["y"] for point in model.canonical["points"]), "d-alternative": model.canonical["path"], "data-role": "sample-trace", "data-primitive": "voltage-polyline", "fill": "none"}),
        line(0, model.canonical["high_threshold_y"], 120, model.canonical["high_threshold_y"], "high-threshold-rule", {"stroke-dasharray": "3 2"}),
        line(0, model.canonical["low_threshold_y"], 120, model.canonical["low_threshold_y"], "low-threshold-rule", {"stroke-dasharray": "3 2"}),
    ]
    children = [
        rect(0, 0, 120, 48, "waveform-viewport", {"fill": "#ffffff"}),
        node("g", {"clip-path": "url(#wave-clip)", "transform": "translate(" + transform["translate_x"] + " 0) scale(" + transform["scale_x"] + " 1)", "data-view-transform": transform["translate_x"] + "," + transform["scale_x"]}, children=inner[:1]),
        line(0, model.canonical["high_threshold_y"], 120, model.canonical["high_threshold_y"], "high-threshold", {"data-primitive": "high-threshold-rule", "stroke-dasharray": "3 2"}),
        line(0, model.canonical["low_threshold_y"], 120, model.canonical["low_threshold_y"], "low-threshold", {"data-primitive": "low-threshold-rule", "stroke-dasharray": "3 2"}),
        line(cursor_x, 0, cursor_x, 48, "selection-cursor", {"data-primitive": "selection-rule-and-marker", "data-selected-index": str(model.selected_index)}),
        node("circle", {"cx": fmt(cursor_x), "cy": fmt(cursor_y), "r": "1.4", "data-role": "selection-marker", "data-selected-index": str(model.selected_index), "data-reading-state": selected["state"]}),
        text_node(2, 5, "2000 mV", "high-threshold-label"),
        text_node(2, 47, "800 mV", "low-threshold-label"),
    ]
    return node("g", {"id": "waveform", "transform": f"translate({fmt(origin_x)} {fmt(origin_y)})", "data-zoom-percent": state["zoom_percent"], "data-window-samples": str(model.window_samples)}, children=children)


def build_svg(fixture, model):
    canonical = model.canonical
    selected = model.samples[model.selected_index]
    reading = format_reading(selected)
    instrument = fixture["instrument"]
    notes = wrap_text(instrument["inspection_note"], 168, 2, "inspection-note")
    svg_style = (
        "text{fill:#20292f;font-family:monospace}"
        "line{fill:none;stroke:#20292f;stroke-width:.35;vector-effect:non-scaling-stroke}"
        "polyline{fill:none;stroke:#075d72;stroke-width:.65;vector-effect:non-scaling-stroke}"
        "rect[data-role=waveform-viewport],rect[data-role=sheet-boundary]{stroke:#71818a;stroke-width:.35}"
        "circle{fill:#ffffff;stroke:#a33b24;stroke-width:.5}"
        "[data-role=high-threshold],[data-role=low-threshold]{stroke:#71818a}"
        "[data-role=selection-cursor]{stroke:#a33b24}"
        "[data-role=selected-time],[data-role=selected-voltage]{font-weight:700}"
    )
    children = [
        node("title", {"id": "instrument-title"}, text=instrument["name"] + " — " + model.layout),
        node("desc", {"id": "instrument-desc"}, text=instrument["description"] + " The canonical 33-sample waveform is not smoothed."),
        node("style", text=svg_style),
        node("defs", children=[node("clipPath", {"id": "wave-clip"}, children=[rect(0, 0, 120, 48, "waveform-clip")])]),
        rect(D("0.5"), D("0.5"), 179, 119, "sheet-boundary", {"fill": "#ffffff"}),
        text_node(6, 8, instrument["name"] + " / " + instrument["revision"] + " / 250 us", "instrument-registration", "registration", {"font-weight": "700"}),
        text_node(6, 14, instrument["channel_label"], "channel-label", "channel-label", {"font-size": "2.2"}),
        multiline(6, 20, notes, "inspection-note", "inspection-note"),
    ]
    if model.layout == "waveform-first":
        children.extend([
            waveform_group(model, 6, 32),
            text_node(134, 38, reading["time_ms"] + " ms", "selected-time", "selected-time", {"font-size": "6", "font-variant-numeric": "tabular-nums"}),
            text_node(134, 47, reading["voltage_mv"] + " mV", "selected-voltage", "selected-voltage", {"font-size": "5", "font-variant-numeric": "tabular-nums"}),
            text_node(134, 54, "sample " + str(model.selected_index) + " / " + selected["state"], "selected-state", "selected-state", {"font-size": "2.2"}),
            text_node(134, 60, str(model.window_samples) + " samples / " + model.snapshot_without_svg()["zoom_percent"] + "%", "zoom-readout", "zoom-readout", {"font-size": "2.2"}),
        ])
        role_x, role_y, role_step = 134, 68, 6
        sample_x, sample_y = 6, 88
    else:
        children.extend([
            text_node(6, 36, reading["time_ms"] + " ms", "selected-time", "selected-time", {"font-size": "8", "font-variant-numeric": "tabular-nums"}),
            text_node(6, 45, reading["voltage_mv"] + " mV", "selected-voltage", "selected-voltage", {"font-size": "6", "font-variant-numeric": "tabular-nums"}),
            text_node(6, 51, "sample " + str(model.selected_index) + " / " + selected["state"], "selected-state", "selected-state", {"font-size": "2.2"}),
            waveform_group(model, 54, 64),
        ])
        role_x, role_y, role_step = 6, 58, 5
        sample_x, sample_y = 6, 96
    for index, role in enumerate(fixture["measurement_roles"]):
        children.append(text_node(role_x, role_y + index * role_step, role["id"] + " = " + role["primitive"], "measurement-role", "role-" + role["id"], {"font-size": "1.6", "data-primitive": role["primitive"]}))
    children.extend([
        text_node(sample_x, sample_y, "selected sample / exact source row", "sample-table-heading", "sample-table-heading", {"font-size": "2", "font-weight": "700"}),
        text_node(sample_x, sample_y + 5, f"index {model.selected_index:02d} / {reading['time_ms']} ms / {reading['voltage_mv']} mV / {selected['state']}", "sample-table-row", "selected-sample-row", {"font-family": "monospace", "font-variant-numeric": "tabular-nums", "font-size": "2.2", "data-sample-index": str(model.selected_index)}),
        text_node(6, 113, "ZOOM / 16 TO 8 SAMPLES = 200%; SELECTION DOES NOT REWRITE ACQUISITION", "scale-constraint", "scale-constraint", {"font-size": "1.8"}),
    ])
    return node("svg", {
        "viewBox": "0 0 180 120", "width": "180mm", "height": "120mm", "role": "img",
        "aria-labelledby": "instrument-title instrument-desc", "font-size": "2.4", "data-layout": model.layout,
        "data-instrument-id": instrument["id"], "data-time-unit": "ms", "data-source-time-unit": "us",
        "data-voltage-unit": "mV", "data-canonical-path-sha256": sha256_bytes(canonical["path"].encode("ascii")),
        "data-selected-index": str(model.selected_index), "data-window-samples": str(model.window_samples),
    }, children=children)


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


def local_name(tag):
    return tag.rsplit("}", 1)[-1]


def element_text(element):
    return " ".join(" ".join(element.itertext()).split())


def semantic_content(snapshot):
    return {
        "instrument": snapshot["instrument"], "acquisition": snapshot["acquisition"],
        "canonical_waveform": snapshot["canonical_waveform"], "measurement_roles": snapshot["measurement_roles"],
        "selected_index": snapshot["selected_index"], "selected_sample": snapshot["selected_sample"],
        "start_index": snapshot["start_index"], "window_samples": snapshot["window_samples"],
        "visible_sample_indices": snapshot["visible_sample_indices"], "view_transform": snapshot["view_transform"],
    }


def inspect_svg(data, fixture, model):
    snapshot = model.snapshot()
    expected = snapshot["svg"]
    root = ET.fromstring(data)
    for key, value in expected["attrs"].items():
        if root.attrib.get(key) != value:
            raise GeometryError(f"SVG root {key} differs: {root.attrib.get(key)!r} != {value!r}")
    polylines = [element for element in root.iter() if element.attrib.get("data-role") == "sample-trace"]
    if len(polylines) != 1 or polylines[0].attrib.get("d-alternative") != model.canonical["path"]:
        raise GeometryError("canonical waveform path or smoothing invariant differs")
    for role in fixture["measurement_roles"]:
        if role["id"] == "sample-state":
            continue  # textual state is carried by the marker, selected row and native sample table.
        matches = [element for element in root.iter() if element.attrib.get("data-primitive") == role["primitive"]]
        if not matches:
            raise GeometryError(f"{role['id']}: owned primitive is missing")
    selected_rows = [element for element in root.iter() if element.attrib.get("data-content-id") == "selected-sample-row"]
    if len(selected_rows) != 1 or str(model.selected_index) not in element_text(selected_rows[0]) or format_reading(model.samples[model.selected_index])["voltage_mv"] not in element_text(selected_rows[0]):
        raise GeometryError("readout role and selected source row are inconsistent")
    reading = format_reading(model.samples[model.selected_index])
    required_text = {
        "selected-time": reading["time_ms"] + " ms",
        "selected-voltage": reading["voltage_mv"] + " mV",
        "selected-state": "sample " + str(model.selected_index) + " / " + model.samples[model.selected_index]["state"],
    }
    for content_id, expected_text in required_text.items():
        matches = [element for element in root.iter() if element.attrib.get("data-content-id") == content_id]
        if len(matches) != 1 or element_text(matches[0]) != expected_text:
            raise GeometryError(f"{content_id}: readout role differs from selected source sample")
    for element in root.iter():
        if element.attrib.get("data-role") == "inspection-note":
            if element_text(element) != normalized_text(fixture["instrument"]["inspection_note"]):
                raise GeometryError("long inspection label was clipped")
            size = D(element.attrib["font-size"])
            maximum = D(element.attrib["data-max-width"])
            for child in element:
                if local_name(child.tag) == "tspan" and estimated_width(element_text(child), size) > maximum:
                    raise GeometryError("long inspection label exceeds its declared measure")
        if local_name(element.tag) == "text" and "x" in element.attrib and not any(local_name(child.tag) == "tspan" for child in element):
            x, y = D(element.attrib["x"]), D(element.attrib["y"])
            # Local waveform labels use the waveform group's bounds; sheet text uses 6..174.
            is_local = element.attrib.get("data-role") in {"high-threshold-label", "low-threshold-label"}
            if is_local:
                continue
            size = D(element.attrib.get("font-size", root.attrib.get("font-size", "2.4")))
            width = estimated_width(element_text(element), size)
            anchor = element.attrib.get("text-anchor", "start")
            left = x - width / 2 if anchor == "middle" else x - width if anchor == "end" else x
            right = x + width / 2 if anchor == "middle" else x if anchor == "end" else x + width
            if left < 6 or right > 174 or y < 6 or y > 114:
                raise GeometryError(f"{element.attrib.get('data-content-id', 'text')}: text origin leaves safe sheet")
    return {"root": root, "expected": snapshot}


def assert_alternative(primary, alternative):
    if semantic_content(primary["expected"]) != semantic_content(alternative["expected"]):
        raise GeometryError("layout alternatives changed semantic sample content")
    if primary["expected"]["layout"] == alternative["expected"]["layout"]:
        raise GeometryError("non-structural alternative: hierarchy did not change")
    primary_wave = next(element for element in primary["root"].iter() if element.attrib.get("id") == "waveform")
    alternative_wave = next(element for element in alternative["root"].iter() if element.attrib.get("id") == "waveform")
    if primary_wave.attrib.get("transform") == alternative_wave.attrib.get("transform"):
        raise GeometryError("non-structural alternative: waveform hierarchy did not move")
    if primary["expected"]["canonical_waveform"] != alternative["expected"]["canonical_waveform"]:
        raise GeometryError("alternative rewrote canonical points")


def native_canvas_geometry(model, width=720, height=280):
    """Real Tk canvas coordinates derived from the same samples and view state."""
    if width < 240 or height < 120:
        raise GeometryError("native waveform canvas requires at least 240 by 120 pixels")
    # Presentation-only rails keep threshold labels and status text off acquired samples.
    # Canonical coordinates and measurement values are unchanged by these pixel bounds.
    plot_left, plot_top = D(96), D(44)
    plot_right, plot_bottom = D(width) - D(12), D(height) - D(20)
    if plot_right <= plot_left or plot_bottom <= plot_top:
        raise GeometryError("native waveform needs room for label rails and acquired samples")
    draw_width, draw_height = plot_right - plot_left, plot_bottom - plot_top
    label_x = plot_left / 2
    status_x, status_y = D(width) / 2, plot_top / 2
    scale_x, translate_x = model.view_transform_exact()
    points = []
    selected_point = None
    visible_indices = set(range(model.start_index, model.start_index + model.window_samples))
    for point in model.canonical["points"]:
        canonical_x = D(point["x"]) * scale_x + translate_x
        x = plot_left + canonical_x / 120 * draw_width
        y = plot_top + D(point["y"]) / 48 * draw_height
        if point["sample_index"] == model.selected_index:
            selected_point = [float(x), float(y)]
        if point["sample_index"] in visible_indices and 0 <= canonical_x <= 120:
            points.append([float(x), float(y)])
    high_y = plot_top + D(model.canonical["high_threshold_y"]) / 48 * draw_height
    low_y = plot_top + D(model.canonical["low_threshold_y"]) / 48 * draw_height
    return {
        "waveform_points": points, "selected_point": selected_point,
        "visible_sample_indices": sorted(visible_indices),
        "canvas_size": [width, height],
        "plot_bounds": [float(plot_left), float(plot_top), float(plot_right), float(plot_bottom)],
        "status_label_center": [float(status_x), float(status_y)],
        "high_label_center": [float(label_x), float(high_y)],
        "low_label_center": [float(label_x), float(low_y)],
        "high_threshold_y": float(high_y), "low_threshold_y": float(low_y),
        "selected_index": model.selected_index, "window_samples": model.window_samples,
        "canonical_path_sha256": sha256_bytes(model.canonical["path"].encode("ascii")),
    }


def apply_trace(model):
    states = [model.snapshot("initial")]
    for event in model.fixture["trace_actions"]:
        action = event["action"]
        if action == "select":
            model.select_sample(event["index"])
        elif action == "next_sample":
            model.next_sample()
        elif action == "zoom_in":
            model.zoom_in()
        elif action == "zoom_out":
            model.zoom_out()
        else:
            raise GeometryError(f"unknown trace action {action}")
        states.append(model.snapshot(action + (":" + str(event["index"]) if action == "select" else "")))
    return states


def build_report(fixture, fixture_hash):
    traces = {layout: apply_trace(InstrumentModel(fixture, layout)) for layout in LAYOUTS}
    zoomed = InstrumentModel(fixture, "waveform-first").select_sample(10).zoom_in().snapshot("zoomed-200")
    return {
        "generator": GENERATOR, "version": VERSION, "content_fixture_sha256": fixture_hash,
        "instrument": fixture["instrument"], "acquisition": fixture["acquisition"],
        "samples": samples(fixture), "measurement_roles": fixture["measurement_roles"],
        "canonical_waveform": canonical_geometry(fixture), "state_trace": traces, "zoomed_200": zoomed,
    }


def write_output(path, data):
    if path:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_bytes(data)
    else:
        sys.stdout.buffer.write(data)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, default=Path(__file__).with_name("fixture.json"))
    parser.add_argument("--layout", choices=LAYOUTS, default="waveform-first")
    parser.add_argument("--format", choices=("json", "svg", "normalized-svg", "report"), default="json")
    parser.add_argument("--select", type=int)
    parser.add_argument("--zoom-in", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    try:
        fixture = load_fixture(args.fixture)
        model = InstrumentModel(fixture, args.layout)
        if args.select is not None:
            model.select_sample(args.select)
        if args.zoom_in:
            model.zoom_in()
        if args.format == "report":
            payload = dump_json(build_report(fixture, sha256_bytes(args.fixture.read_bytes()))).encode("utf-8")
        elif args.format == "json":
            payload = dump_json(model.snapshot()).encode("utf-8")
        else:
            payload = xml_bytes(build_svg(fixture, model), normalized=args.format == "normalized-svg")
        write_output(args.output, payload)
    except (GeometryError, InvalidOperation, KeyError, ValueError) as exc:
        parser.exit(2, f"error: {exc}\n")


if __name__ == "__main__":
    main()
