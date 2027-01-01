#!/usr/bin/env python3
"""Original deterministic diagnostic state model and state-proof SVG generator."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
from xml.sax.saxutils import escape, quoteattr
import xml.etree.ElementTree as ET

GENERATOR = "helix-brutalist-diagnostic-core"
VERSION = "1.0.0"
VARIANTS = ("raw-flow", "grouped-disclosure")
STATES = ("open", "acknowledged", "resolved")
PROBES = ("pass", "fail")
SVG_NS = "http" + "://" + "www.w3.org/2000/svg"
FOCUS_HELP = {
    "event-tree": "Up/Down select; Left/Right disclose",
    "event-detail": "Read the full condition and action",
    "acknowledge": "Alt+A marks an open item seen",
    "recheck": "Alt+R evaluates the stored probe",
    "next-open": "Alt+N selects the next open event",
    "toggle-layout": "Alt+G changes hierarchy, not content",
    "announce": "Read the latest result and collision text",
}


class ModelError(ValueError):
    """An invalid fixture or operation rather than a silent state mutation."""


def canonical_json(value):
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def digest_json(value):
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def read_fixture(path):
    raw = Path(path).read_bytes()
    try:
        fixture = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ModelError(f"invalid diagnostic fixture: {exc}") from exc
    validate_fixture(fixture)
    return fixture, raw


def validate_fixture(fixture):
    if fixture.get("schema_version") != 1 or fixture.get("fixture_version") != "1.0.0":
        raise ModelError("unsupported diagnostic fixture version")
    system = fixture.get("system", {})
    if system.get("mode") != "offline-simulation" or not system.get("name") or not system.get("notice"):
        raise ModelError("fixture must be named and explicitly limited to offline simulation")
    events = fixture.get("events")
    if not isinstance(events, list) or len(events) != 5:
        raise ModelError("diagnostic fixture requires exactly five original events")
    required = {"id", "group", "title", "state", "reading", "expected", "detail", "next_action", "probe_result"}
    identifiers = []
    for event in events:
        if set(event) != required:
            raise ModelError("each event needs the complete explicit condition/action inventory")
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", event["id"]):
            raise ModelError(f"invalid event ID: {event['id']}")
        if event["state"] not in STATES or event["probe_result"] not in PROBES:
            raise ModelError(f"{event['id']}: unknown state or probe result")
        if not all(isinstance(event[key], str) and event[key] for key in required - {"state", "probe_result"}):
            raise ModelError(f"{event['id']}: empty textual state or action")
        identifiers.append(event["id"])
    if len(set(identifiers)) != len(identifiers):
        raise ModelError("duplicate event IDs create a selection collision")
    groups = fixture.get("groups", [])
    group_ids = [group.get("id") for group in groups]
    if group_ids != ["attention", "ledger"] or any(not group.get("label") for group in groups):
        raise ModelError("attention and ledger groups are required")
    if any(event["group"] not in group_ids for event in events):
        raise ModelError("event references a missing disclosure group")
    ancestors = next(event for event in events if event["id"] == "air-feed")
    if ancestors["probe_result"] != "fail":
        raise ModelError("the failing-recheck branch was removed")
    focus = fixture.get("focus_order")
    if focus != list(FOCUS_HELP):
        raise ModelError("accessible focus order must contain every declared target exactly once")
    script = fixture.get("script", [])
    if [step.get("op") for step in script] != [
        "select", "acknowledge", "acknowledge", "recheck", "next-open", "acknowledge", "recheck", "acknowledge", "focus"
    ]:
        raise ModelError("fixture script must exercise recovery, collision and focus branches")
    return fixture


class DiagnosticSession:
    """One shared state machine used by both the Tk shell and headless exports."""

    def __init__(self, fixture):
        validate_fixture(fixture)
        self.fixture = copy.deepcopy(fixture)
        self.events = {event["id"]: dict(event) for event in self.fixture["events"]}
        self.order = [event["id"] for event in self.fixture["events"]]
        self.selected = None
        self.revision = 0
        self.focus = "event-tree"
        self.announcement = "Select a condition. States and allowed actions are written in text."

    def snapshot(self):
        return {
            "events": [
                {key: self.events[event_id][key] for key in ("id", "group", "title", "state", "reading", "expected", "detail", "next_action", "probe_result")}
                for event_id in self.order
            ],
            "selected_event_id": self.selected,
            "revision": self.revision,
            "focus": self.focus,
        }

    def state_digest(self):
        return digest_json(self.snapshot())

    def _result(self, operation, accepted, event_id=None, transition=None, collision=None, before=None, announcement=None):
        if announcement is not None:
            self.announcement = announcement
        return {
            "operation": operation,
            "accepted": accepted,
            "event_id": event_id,
            "transition": transition,
            "collision": collision,
            "selected_event_id": self.selected,
            "focus": self.focus,
            "focus_instruction": FOCUS_HELP[self.focus],
            "state_revision": self.revision,
            "state_sha256_before": before,
            "state_sha256_after": self.state_digest(),
            "announcement": self.announcement,
        }

    def _choose(self, event_id):
        if event_id is None:
            event_id = self.selected
        if event_id not in self.events:
            raise ModelError(f"unknown selected event: {event_id}")
        return event_id

    def apply(self, action):
        operation = action.get("op")
        before = self.state_digest()
        if operation == "focus":
            target = action.get("target")
            if target not in FOCUS_HELP:
                return self._result(operation, False, collision="focus-target-unavailable", before=before, announcement=f"Focus target {target} is unavailable; {self.focus} retains focus.")
            self.focus = target
            return self._result(operation, True, before=before, announcement=f"Focus is {target}. {FOCUS_HELP[target]}")
        if operation == "select":
            event_id = action.get("event_id")
            if event_id not in self.events:
                return self._result(operation, False, event_id=event_id, collision="selection-target-missing", before=before, announcement=f"{event_id} is not an event; the prior selection and focus remain.")
            self.selected = event_id
            self.focus = "event-tree"
            self.revision += 1
            return self._result(operation, True, event_id=event_id, before=before, announcement=f"Selected {event_id}: {self.events[event_id]['state']}. {self.events[event_id]['next_action']}")
        event_id = self._choose(action.get("event_id"))
        event = self.events[event_id]
        if operation == "acknowledge":
            if event["state"] != "open":
                collision = "already-acknowledged" if event["state"] == "acknowledged" else "invalid-transition"
                return self._result(operation, False, event_id, collision=collision, before=before, announcement=f"Acknowledge collision: {event_id} is {event['state']}, not open. No event state or focus changed.")
            event["state"] = "acknowledged"
            self.focus = "recheck"
            self.revision += 1
            return self._result(operation, True, event_id, "open -> acknowledged", before=before, announcement=f"{event_id} acknowledged. The condition is not resolved; Recheck now has focus.")
        if operation == "recheck":
            if event["state"] != "acknowledged":
                return self._result(operation, False, event_id, collision="invalid-transition", before=before, announcement=f"Recheck collision: {event_id} is {event['state']}. Acknowledge an open item before probing.")
            outcome = event["probe_result"]
            event["state"] = "resolved" if outcome == "pass" else "acknowledged"
            self.focus = "next-open" if outcome == "pass" else "recheck"
            self.revision += 1
            transition = f"acknowledged -> {event['state']}"
            message = "probe passed; resolved" if outcome == "pass" else "probe failed; remains acknowledged"
            return self._result(operation, True, event_id, transition, before=before, announcement=f"{event_id}: {message}. {FOCUS_HELP[self.focus]}")
        if operation == "next-open":
            start = self.order.index(self.selected) + 1 if self.selected in self.order else 0
            candidates = self.order[start:] + self.order[:start]
            selected = next((candidate for candidate in candidates if self.events[candidate]["state"] == "open"), None)
            if selected is None:
                return self._result(operation, False, event_id, collision="no-open-event", before=before, announcement="No open event exists; selection and focus remain unchanged.")
            self.selected = selected
            self.focus = "event-tree"
            self.revision += 1
            return self._result(operation, True, selected, before=before, announcement=f"Next open condition: {selected}. {self.events[selected]['next_action']}")
        raise ModelError(f"unsupported diagnostic operation: {operation}")

    def topology(self, variant):
        if variant not in VARIANTS:
            raise ModelError(f"unknown presentation: {variant}")
        nodes = []
        if variant == "grouped-disclosure":
            for group in self.fixture["groups"]:
                group_events = [event for event in self.fixture["events"] if event["group"] == group["id"]]
                nodes.append({"id": f"group-{group['id']}", "kind": "group", "parent": None, "label": f"{group['label']} / {len(group_events)}", "event_id": None, "depth": 0})
                for event in group_events:
                    nodes.append(self._event_node(event, f"group-{group['id']}", 1))
        else:
            for event in self.fixture["events"]:
                nodes.append(self._event_node(event, None, 0))
        return nodes

    def _event_node(self, event, parent, depth):
        current = self.events[event["id"]]
        return {
            "id": f"event-{event['id']}", "kind": "event", "parent": parent,
            "label": f"{event['id']} / {current['state']} / {current['reading']}",
            "event_id": event["id"], "state": current["state"], "depth": depth,
            "selected": event["id"] == self.selected,
        }


def run_report(fixture, fixture_bytes, variant):
    if variant not in VARIANTS:
        raise ModelError(f"unknown presentation: {variant}")
    session = DiagnosticSession(fixture)
    initial = session.snapshot()
    results = [session.apply(step) for step in fixture["script"]]
    topology = session.topology(variant)
    report = {
        "schema_version": 1,
        "generator": GENERATOR,
        "generator_version": VERSION,
        "variant": variant,
        "system": fixture["system"],
        "content_fixture_sha256": hashlib.sha256(fixture_bytes).hexdigest(),
        "semantic_event_sha256": digest_json(fixture["events"]),
        "initial_state": initial,
        "final_state": session.snapshot(),
        "final_announcement": session.announcement,
        "operations": results,
        "collisions": [result["collision"] for result in results if result["collision"]],
        "events": [
            {key: session.events[event_id][key] for key in ("id", "group", "title", "state", "reading", "expected", "detail", "next_action")}
            for event_id in session.order
        ],
        "focus_order": fixture["focus_order"],
        "focus_help": FOCUS_HELP,
        "topology": topology,
        "keyboard": {"tree": "Up/Down/Home/End; Left/Right collapse/expand", "shortcuts": {"Alt+A": "acknowledge", "Alt+R": "recheck", "Alt+N": "next-open", "Alt+G": "toggle-layout", "F6": "cycle-focus"}},
        "evidence_limit": "Deterministic model/export evidence only; this document is not a native widget execution, rendered window, screen-reader or real-device observation.",
    }
    assert_report(report, fixture)
    return report


def assert_report(report, fixture):
    events = report["final_state"]["events"]
    states = {event["id"]: event["state"] for event in events}
    expected = {"air-feed": "acknowledged", "return-sensor": "resolved", "filter-delta": "open", "fan-belt": "resolved", "self-test": "resolved"}
    if states != expected:
        raise ModelError(f"recovery script reached unexpected states: {states}")
    if report["final_state"]["selected_event_id"] != "return-sensor" or report["final_state"]["focus"] != "announce":
        raise ModelError("selection or final keyboard focus drifted")
    if report["collisions"] != ["already-acknowledged", "invalid-transition"]:
        raise ModelError("expected no-op collision evidence is missing")
    repeat = report["operations"][2]
    if repeat["accepted"] or repeat["state_sha256_before"] != repeat["state_sha256_after"]:
        raise ModelError("repeated acknowledgement mutated state despite its collision")
    failed_probe = report["operations"][3]
    if failed_probe["transition"] != "acknowledged -> acknowledged":
        raise ModelError("failed probe did not retain acknowledged state")
    passed_probe = report["operations"][6]
    if passed_probe["transition"] != "acknowledged -> resolved" or passed_probe["focus"] != "next-open":
        raise ModelError("passing probe did not expose recovery and next focus")
    source_by_id = {event["id"]: event for event in fixture["events"]}
    for exported in report["events"]:
        source = source_by_id[exported["id"]]
        for key in ("title", "reading", "expected", "detail", "next_action"):
            if exported[key] != source[key]:
                raise ModelError(f"{exported['id']}: exported visible/accessible content drifted")
    if set(report["focus_help"]) != set(report["focus_order"]) or report["focus_order"] != list(FOCUS_HELP):
        raise ModelError("focus help and focus sequence disagree")
    if report["focus_help"] != FOCUS_HELP:
        raise ModelError("focus instructions differ from the shared keyboard model")
    event_nodes = [node for node in report["topology"] if node["kind"] == "event"]
    if [node["event_id"] for node in event_nodes] != list(source_by_id):
        raise ModelError("topology changed source order or event membership")
    if report["variant"] == "raw-flow":
        if len(report["topology"]) != 5 or any(node["parent"] is not None for node in report["topology"]):
            raise ModelError("raw flow must expose five flat event nodes")
    else:
        if len([node for node in report["topology"] if node["kind"] == "group"]) != 2 or len(event_nodes) != 5:
            raise ModelError("grouped disclosure must retain five events under two parents")
        if any(node["depth"] != 1 for node in event_nodes):
            raise ModelError("grouped events lost their parent depth")


def assert_structural_alternatives(primary, alternative):
    if primary["content_fixture_sha256"] != alternative["content_fixture_sha256"] or primary["semantic_event_sha256"] != alternative["semantic_event_sha256"]:
        raise ModelError("diagnostic alternatives do not use the same content")
    if primary["events"] != alternative["events"] or primary["final_state"] != alternative["final_state"]:
        raise ModelError("diagnostic hierarchy changed semantic state")
    if primary["operations"] != alternative["operations"] or primary["focus_order"] != alternative["focus_order"]:
        raise ModelError("diagnostic hierarchy changed actions or keyboard focus order")
    if primary["topology"] == alternative["topology"]:
        raise ModelError("non-structural alternative: hierarchy did not change")


def estimated_width(text, size):
    return sum(0.30 if char == " " else 0.70 if char in "MW" else 0.60 for char in text) * size


def attributes(items):
    return " ".join(f"{key}={quoteattr(str(value))}" for key, value in items)


def wrap_words(text, width, size):
    lines, current = [], ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if estimated_width(word, size) > width:
            raise ModelError(f"unbreakable word exceeds state-proof measure: {word}")
        if current and estimated_width(candidate, size) > width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def render_state_svg(report):
    """Serialize generated model state; this is not a screenshot of native widgets."""
    lines = [
        '<svg xmlns="http&#x3A;//www.w3.org/2000/svg" width="1000" height="660" viewBox="0 0 1000 660" data-generator="' + GENERATOR + '" data-variant="' + report["variant"] + '">',
        '<title>BENCH 04 explicit state and focus proof</title>',
        '<desc>Original deterministic export of the shared diagnostic model. Not a native window capture.</desc>',
        '<rect x="0" y="0" width="1000" height="660" fill="#f4f4f0"/>',
        '<rect x="16" y="16" width="968" height="628" fill="none" stroke="#161616" stroke-width="2"/>',
        '<text x="32" y="52" font-family="monospace" font-size="22" font-weight="700" fill="#161616">BENCH 04 / AIR LOOP — OFFLINE SIMULATION</text>',
        f'<text x="32" y="76" font-family="monospace" font-size="13" fill="#161616">STRUCTURE: {report["variant"]} / TEXT STATES / NO DEVICE CONNECTION</text>',
    ]
    y = 104
    for node in report["topology"]:
        if node["kind"] == "group":
            lines.append(f'<g data-group-id="{node["id"]}" data-depth="0">')
            lines.append(f'<rect x="24" y="{y}" width="452" height="30" fill="#161616"/>')
            lines.append(f'<text x="34" y="{y + 20}" font-family="monospace" font-size="13" font-weight="700" fill="#f4f4f0">{escape(node["label"])}</text></g>')
            y += 36
        else:
            event = next(item for item in report["events"] if item["id"] == node["event_id"])
            x = 24 + node["depth"] * 28
            width = 452 - node["depth"] * 28
            border = 4 if node["selected"] else 1
            lines.append(f'<g data-event-id="{event["id"]}" data-state="{event["state"]}" data-parent="{node["parent"] or "root"}" data-selected="{str(node["selected"]).lower()}">')
            lines.append(f'<rect x="{x}" y="{y}" width="{width}" height="58" fill="#ffffff" stroke="#161616" stroke-width="{border}"/>')
            lines.append(f'<text x="{x + 10}" y="{y + 21}" font-family="monospace" font-size="14" font-weight="700" fill="#161616">{escape(event["id"])} / {event["state"].upper()}</text>')
            lines.append(f'<text x="{x + 10}" y="{y + 45}" font-family="monospace" font-size="12" fill="#161616">{escape(event["reading"])} / {escape(event["expected"])}</text></g>')
            y += 64
    selected = next(event for event in report["events"] if event["id"] == report["final_state"]["selected_event_id"])
    lines.extend([
        '<g data-region="event-detail">',
        '<rect x="496" y="104" width="472" height="224" fill="#ffffff" stroke="#161616" stroke-width="2"/>',
        f'<text x="512" y="130" font-family="monospace" font-size="16" font-weight="700" fill="#161616">SELECTED: {escape(selected["id"])} / {escape(selected["state"].upper())}</text>',
    ])
    text_y = 154
    for field in ("title", "detail", "next_action"):
        for wrapped in wrap_words(selected[field], 420, 12):
            lines.append(f'<text x="512" y="{text_y}" font-family="monospace" font-size="12" fill="#161616">{escape(wrapped)}</text>')
            text_y += 17
        text_y += 6
    lines.extend(['</g>', '<g data-region="announce">', '<rect x="496" y="344" width="472" height="126" fill="#ffffff" stroke="#161616" stroke-width="2"/>'])
    text_y = 370
    for wrapped in wrap_words(report["final_announcement"], 420, 12):
        lines.append(f'<text x="512" y="{text_y}" font-family="monospace" font-size="12" fill="#161616">{escape(wrapped)}</text>')
        text_y += 17
    lines.extend(['</g>', '<g data-region="focus-order">', '<text x="496" y="500" font-family="monospace" font-size="13" font-weight="700" fill="#161616">TAB / F6 ACTION ORDER</text>'])
    for index, target in enumerate(report["focus_order"]):
        x = 496 + (index % 3) * 158
        button_y = 516 + (index // 3) * 38
        lines.append(f'<g data-focus-step="{index + 1}" data-focus-target="{target}"><rect x="{x}" y="{button_y}" width="148" height="30" fill="none" stroke="#161616"/><text x="{x + 6}" y="{button_y + 20}" font-family="monospace" font-size="11" fill="#161616">{index + 1} {escape(target)}</text></g>')
    lines.extend(['</g>', '<text x="32" y="626" font-family="monospace" font-size="11" fill="#161616">MODEL EXPORT / NOT A GUI CAPTURE / FAILING PROBE REMAINS ACKNOWLEDGED</text>', '</svg>', ''])
    return "\n".join(lines)


def local_name(name):
    return name.split("}", 1)[-1]


def canonical_xml(xml_bytes):
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as exc:
        raise ModelError(f"invalid state-proof XML: {exc}") from exc

    def emit(node, depth=0):
        attrs = sorted((local_name(key), value) for key, value in node.attrib.items())
        if node is root:
            attrs.append(("xmlns", SVG_NS))
            attrs.sort()
        start = "  " * depth + "<" + local_name(node.tag)
        if attrs:
            start += " " + attributes(attrs)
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


def inspect_state_svg(xml_bytes, report):
    root = ET.fromstring(xml_bytes)
    if local_name(root.tag) != "svg" or root.get("data-variant") != report["variant"] or root.get("viewBox") != "0 0 1000 660":
        raise ModelError("state proof lost its deterministic identity or dimensions")
    groups = root.findall(f".//{{{SVG_NS}}}g[@data-event-id]")
    if len(groups) != 5 or {node.get("data-event-id") for node in groups} != {event["id"] for event in report["events"]}:
        raise ModelError("state proof dropped or duplicated an event")
    state_map = {event["id"]: event["state"] for event in report["events"]}
    for node in groups:
        if node.get("data-state") != state_map[node.get("data-event-id")]:
            raise ModelError("state proof text/state attributes disagree with shared model")
        text = " ".join(node.itertext())
        if node.get("data-state").upper() not in text:
            raise ModelError("event state depends on color rather than visible text")
    focus = root.findall(f".//{{{SVG_NS}}}g[@data-focus-target]")
    if [node.get("data-focus-target") for node in focus] != report["focus_order"]:
        raise ModelError("state proof focus targets differ from accessible model order")
    for node in root.iter():
        if local_name(node.tag) == "rect":
            x, y = float(node.get("x")), float(node.get("y"))
            if x < 0 or y < 0 or x + float(node.get("width")) > 1000 or y + float(node.get("height")) > 660:
                raise ModelError("state-proof rectangle escapes the export trim")
    return root


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, default=Path(__file__).with_name("fixture.json"))
    parser.add_argument("--variant", choices=VARIANTS, default="raw-flow")
    parser.add_argument("--format", choices=("json", "svg"), default="json")
    parser.add_argument("--normalized", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    try:
        fixture, raw = read_fixture(args.fixture)
        report = run_report(fixture, raw, args.variant)
        if args.format == "json":
            if args.normalized:
                raise ModelError("--normalized applies only to SVG output")
            output = canonical_json(report)
        else:
            svg = render_state_svg(report)
            inspect_state_svg(svg, report)
            output = canonical_xml(svg.encode("utf-8")) if args.normalized else svg
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(output, encoding="utf-8")
        else:
            print(output, end="")
    except (ModelError, OSError) as exc:
        parser.exit(2, f"diagnostic model rejected input: {exc}\n")


if __name__ == "__main__":
    main()
