#!/usr/bin/env python3
"""Shared annotation session, deterministic traces and headless SVG state proofs."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape, quoteattr

GENERATOR = "helix-craft-annotation-core"
VERSION = "1.0.0"
VARIANTS = ("persistent-inspector", "anchored-editor")
FOCUS_ORDER = ("timeline", "editor", "save", "undo", "redo", "layout")
FOCUS_HELP = {
    "timeline": "PageUp/PageDown select; Alt+Left/Right pan; Alt+Up/Down zoom",
    "editor": "Type annotation copy; Ctrl+S or Ctrl+Return saves explicitly",
    "save": "Return saves the selected draft; Ctrl+Z undoes; Ctrl+Y redoes",
    "undo": "Return restores the prior complete editing context",
    "redo": "Return reapplies the next complete editing context",
    "layout": "Ctrl+L moves the same editor without resetting history",
}
SVG_NS = "http" + "://" + "www.w3.org/2000/svg"


class AnnotationError(ValueError):
    """Invalid source content or an unsupported command."""


def canonical_json(value):
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def digest_json(value):
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def canonical_xml(raw):
    return ET.canonicalize(with_comments=False, strip_text=True, rewrite_prefixes=False, from_file=_ReadableXML(raw)) + "\n"


class _ReadableXML:
    def __init__(self, raw):
        self._raw = raw.decode("utf-8") if isinstance(raw, bytes) else str(raw)

    def read(self, _size=-1):
        value, self._raw = self._raw, ""
        return value


def format_time(timestamp_ms):
    seconds, millis = divmod(timestamp_ms, 1000)
    minutes, seconds = divmod(seconds, 60)
    return f"{minutes:02d}:{seconds:02d}.{millis:03d}"


def read_fixture(path):
    raw = Path(path).read_bytes()
    try:
        fixture = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise AnnotationError(f"invalid annotation fixture: {exc}") from exc
    validate_fixture(fixture)
    return fixture, raw


def validate_fixture(fixture):
    if fixture.get("schema_version") != 1 or fixture.get("fixture_version") != VERSION:
        raise AnnotationError("unsupported annotation fixture version")
    recording = fixture.get("recording", {})
    if recording.get("id") != "synthetic-workbench-take-07":
        raise AnnotationError("the owned synthetic recording identity is missing")
    if "no audio file" not in recording.get("origin", "") or "arbitrary synthetic" not in recording.get("amplitude_unit", ""):
        raise AnnotationError("synthetic/non-measurement provenance must remain explicit")
    duration = recording.get("duration_ms")
    samples = recording.get("samples")
    if duration != 32000 or recording.get("sample_rate_hz") != 8:
        raise AnnotationError("the deterministic synthetic waveform duration/rate changed")
    if not isinstance(samples, list) or len(samples) != 256 or any(not isinstance(v, int) or isinstance(v, bool) or not -100 <= v <= 100 for v in samples):
        raise AnnotationError("waveform requires 256 integer arbitrary-unit samples")
    markers = fixture.get("markers")
    if not isinstance(markers, list) or len(markers) != 6:
        raise AnnotationError("exactly six authored annotation markers are required")
    ids, times = [], []
    for marker in markers:
        if set(marker) != {"id", "timestamp_ms", "label", "note"}:
            raise AnnotationError("each marker needs id/timestamp/label/note and no foreign fields")
        if not re.fullmatch(r"m-[a-z0-9]+", marker["id"]):
            raise AnnotationError(f"invalid marker ID: {marker['id']}")
        if not isinstance(marker["timestamp_ms"], int) or not 0 <= marker["timestamp_ms"] <= duration:
            raise AnnotationError(f"{marker['id']}: timestamp is outside the synthetic take")
        if not marker["label"] or not marker["note"]:
            raise AnnotationError(f"{marker['id']}: annotation copy is empty")
        ids.append(marker["id"])
        times.append(marker["timestamp_ms"])
    if len(set(ids)) != len(ids):
        raise AnnotationError("duplicate marker IDs create selection and draft ambiguity")
    if times != sorted(times) or len(set(times)) != len(times):
        raise AnnotationError("marker timestamps must be unique and increasing")
    initial = fixture.get("initial", {})
    if initial.get("selected_marker_id") not in ids or initial.get("focus") not in FOCUS_ORDER:
        raise AnnotationError("initial selection or focus is invalid")
    if initial.get("viewport_span_ms") != 12000 or not 0 <= initial.get("viewport_center_ms", -1) <= duration:
        raise AnnotationError("initial viewport is invalid")
    expected_ops = ["select", "pan", "zoom", "focus", "edit", "select", "focus", "edit", "commit", "select", "undo", "undo", "undo", "redo", "redo", "redo", "focus"]
    if [step.get("op") for step in fixture.get("script", [])] != expected_ops:
        raise AnnotationError("script must retain draft, navigation, save, undo/redo and focus branches")
    return fixture


class AnnotationSession:
    """One command-stack model shared by real Tk widgets and headless exports."""

    def __init__(self, fixture, variant="persistent-inspector"):
        validate_fixture(fixture)
        if variant not in VARIANTS:
            raise AnnotationError(f"unknown native arrangement: {variant}")
        self.fixture = copy.deepcopy(fixture)
        self.order = [marker["id"] for marker in fixture["markers"]]
        self.saved = {marker["id"]: {"label": marker["label"], "note": marker["note"]} for marker in fixture["markers"]}
        self.drafts = copy.deepcopy(self.saved)
        self.timestamps = {marker["id"]: marker["timestamp_ms"] for marker in fixture["markers"]}
        self.selected = fixture["initial"]["selected_marker_id"]
        self.center = fixture["initial"]["viewport_center_ms"]
        self.span = fixture["initial"]["viewport_span_ms"]
        self.focus = fixture["initial"]["focus"]
        self.layout = variant
        self.undo_stack = []
        self.redo_stack = []
        self.announcement = "Synthetic take ready. marker drafts are preserved until explicit save."
        # Adapter-neutral native editor context. Headless runs leave this None,
        # so their legacy JSON/SVG output remains byte-for-byte compatible.
        self.native_edit_context = None
        self._clamp_view()

    def _clamp_view(self):
        duration = self.fixture["recording"]["duration_ms"]
        self.span = min(duration, max(3000, self.span))
        half = self.span // 2
        self.center = min(duration - half, max(half, self.center))

    def dirty_ids(self):
        return [marker_id for marker_id in self.order if self.drafts[marker_id] != self.saved[marker_id]]

    def selected_timestamp(self):
        return self.timestamps[self.selected]

    def set_native_edit_context(self, context):
        """Attach JSON/native-UI state without retaining a Tk object reference."""
        if context is None:
            self.native_edit_context = None
            return
        if not isinstance(context, dict):
            raise AnnotationError("native edit context must be a neutral mapping with actual widget IDs, not a widget pointer")
        try:
            json.dumps(context, ensure_ascii=False, sort_keys=True, allow_nan=False)
        except (TypeError, ValueError) as exc:
            raise AnnotationError(f"native edit context must be JSON-serializable, not a widget pointer: {exc}") from exc
        if context.get("marker_id") != self.selected:
            raise AnnotationError("native edit context belongs to a different selected marker")
        self.native_edit_context = copy.deepcopy(context)

    def complete_native_context(self, result, context):
        """Finalize a real-widget command after native content/layout callbacks.

        Native adapters call this only after the final focus/caret/selection is
        observable. The command frame then hashes the actual before/after state.
        Focus and undo/redo do not create or duplicate a command here.
        """
        self.set_native_edit_context(context)
        previous_after = result["after"]
        after = self.snapshot()
        result["after"] = copy.deepcopy(after)
        result["state_sha256_after"] = digest_json(after)
        result["commands"] = self.command_state()
        if result["accepted"] and result["operation"] not in ("focus", "undo", "redo") and self.undo_stack:
            command = self.undo_stack[-1]
            if command["after"] == previous_after:
                command["after"] = copy.deepcopy(after)
        return result

    def snapshot(self):
        state = {
            "saved_markers": [{"id": marker_id, **copy.deepcopy(self.saved[marker_id])} for marker_id in self.order],
            "draft_markers": [{"id": marker_id, **copy.deepcopy(self.drafts[marker_id])} for marker_id in self.order],
            "selected_marker_id": self.selected,
            "selected_timestamp_ms": self.selected_timestamp(),
            "selected_timecode": format_time(self.selected_timestamp()),
            "viewport": {"center_ms": self.center, "span_ms": self.span, "start_ms": self.center - self.span // 2, "end_ms": self.center + self.span // 2},
            "focus": self.focus,
            "layout": self.layout,
            "dirty_marker_ids": self.dirty_ids(),
        }
        if self.native_edit_context is not None:
            state["native_edit_context"] = copy.deepcopy(self.native_edit_context)
        return state

    def semantic_snapshot(self):
        state = self.snapshot()
        state.pop("layout")
        return state

    def state_digest(self):
        return digest_json(self.snapshot())

    def semantic_digest(self):
        return digest_json(self.semantic_snapshot())

    def command_state(self):
        return {
            "undo_depth": len(self.undo_stack),
            "redo_depth": len(self.redo_stack),
            "undo_commands": [entry["command"] for entry in self.undo_stack],
            "redo_commands": [entry["command"] for entry in reversed(self.redo_stack)],
        }

    def _restore(self, state):
        self.saved = {item["id"]: {"label": item["label"], "note": item["note"]} for item in state["saved_markers"]}
        self.drafts = {item["id"]: {"label": item["label"], "note": item["note"]} for item in state["draft_markers"]}
        self.selected = state["selected_marker_id"]
        self.center = state["viewport"]["center_ms"]
        self.span = state["viewport"]["span_ms"]
        self.focus = state["focus"]
        self.layout = state["layout"]
        self.native_edit_context = copy.deepcopy(state.get("native_edit_context"))

    def _reveal_selection(self):
        start, end = self.center - self.span // 2, self.center + self.span // 2
        timestamp = self.selected_timestamp()
        if not start <= timestamp <= end:
            self.center = timestamp
            self._clamp_view()

    def _commit_command(self, command, before, announcement):
        after = self.snapshot()
        if before == after:
            return False
        self.undo_stack.append({"command": command, "before": before, "after": after})
        self.redo_stack.clear()
        self.announcement = announcement
        return True

    def _result(self, operation, accepted, before, collision=None):
        after = self.snapshot()
        return {
            "operation": operation,
            "accepted": accepted,
            "collision": collision,
            "selected_marker_id": self.selected,
            "selected_timestamp_ms": self.selected_timestamp(),
            "state_sha256_before": digest_json(before),
            "state_sha256_after": digest_json(after),
            "before": before,
            "after": after,
            "commands": self.command_state(),
            "announcement": self.announcement,
        }

    def apply(self, action):
        operation = action.get("op")
        before = self.snapshot()
        if operation == "focus":
            target = action.get("target")
            if target not in FOCUS_ORDER:
                return self._result(operation, False, before, "focus-target-unavailable")
            self.focus = target
            self.announcement = f"Focus is {target}. {FOCUS_HELP[target]}"
            # Focus is observed in every later command snapshot, but Tab/F6 alone
            # does not clear redo or create spurious content commands.
            return self._result(operation, True, before)
        if operation == "select":
            marker_id = action.get("marker_id")
            if marker_id not in self.saved:
                return self._result(operation, False, before, "selection-target-missing")
            if marker_id != self.selected:
                self.selected = marker_id
                self._reveal_selection()
            self.focus = "timeline"
            self._commit_command(f"select:{marker_id}", before, f"Selected {marker_id} at {format_time(self.selected_timestamp())}; prior drafts remain unsaved and retained.")
            return self._result(operation, True, before)
        if operation == "pan":
            delta = action.get("delta_ms")
            if not isinstance(delta, int) or isinstance(delta, bool) or delta == 0:
                return self._result(operation, False, before, "invalid-pan-delta")
            self.center += delta
            self._clamp_view()
            self.focus = "timeline"
            self._commit_command(f"pan:{delta}", before, f"Panned {delta} ms; {self.selected} remains at {format_time(self.selected_timestamp())}.")
            return self._result(operation, True, before)
        if operation == "zoom":
            direction = action.get("direction")
            if direction not in ("in", "out"):
                return self._result(operation, False, before, "unknown-zoom-direction")
            self.span = max(3000, self.span // 2) if direction == "in" else min(self.fixture["recording"]["duration_ms"], self.span * 2)
            self._clamp_view()
            self.focus = "timeline"
            self._commit_command(f"zoom:{direction}", before, f"Zoomed {direction}; selection and exact timestamp are unchanged.")
            return self._result(operation, True, before)
        if operation == "edit":
            marker = self.drafts[self.selected]
            updated = {
                "label": action.get("label", marker["label"]),
                "note": action.get("note", marker["note"]),
            }
            # Empty intermediate drafts are legal while typing. Explicit save
            # rejects them below; marker switches still retain the exact draft.
            self.drafts[self.selected] = updated
            self.focus = "editor"
            self._commit_command(f"draft:{self.selected}", before, f"Draft changed for {self.selected}; saved content is unchanged until explicit save.")
            return self._result(operation, True, before)
        if operation == "commit":
            marker_id = self.selected
            if self.drafts[marker_id] == self.saved[marker_id]:
                return self._result(operation, False, before, "no-uncommitted-changes")
            if not self.drafts[marker_id]["label"].strip() or not self.drafts[marker_id]["note"].strip():
                return self._result(operation, False, before, "empty-annotation-rejected")
            self.saved[marker_id] = copy.deepcopy(self.drafts[marker_id])
            self.focus = "save"
            self._commit_command(f"save:{marker_id}", before, f"Saved {marker_id} at {format_time(self.selected_timestamp())}; selection and viewport retained.")
            return self._result(operation, True, before)
        if operation == "layout":
            target = action.get("layout")
            if target not in VARIANTS:
                return self._result(operation, False, before, "unknown-layout")
            self.layout = target
            self._commit_command(f"layout:{target}", before, f"Moved the same editor to {target}; content, history, selection, timestamp and focus are retained.")
            return self._result(operation, True, before)
        if operation in ("undo", "redo"):
            source, target = (self.undo_stack, self.redo_stack) if operation == "undo" else (self.redo_stack, self.undo_stack)
            if not source:
                return self._result(operation, False, before, f"nothing-to-{operation}")
            entry = source.pop()
            current = self.snapshot()
            self._restore(entry["before"] if operation == "undo" else entry["after"])
            target.append({"command": entry["command"], "before": entry["before"], "after": entry["after"]})
            self.announcement = f"{operation.title()} restored {entry['command']}: marker, content, viewport, layout and focus come from one snapshot."
            result = self._result(operation, True, before)
            result["restored_command"] = entry["command"]
            result["current_sha256_before_restore"] = digest_json(current)
            return result
        raise AnnotationError(f"unsupported annotation operation: {operation}")


def _operations(report, name):
    return [result for result in report["operations"] if result["operation"] == name]


def run_report(fixture, fixture_bytes, variant):
    if variant not in VARIANTS:
        raise AnnotationError(f"unknown presentation: {variant}")
    session = AnnotationSession(fixture, variant)
    initial = session.snapshot()
    operations = [session.apply(step) for step in fixture["script"]]
    report = {
        "schema_version": 1,
        "generator": GENERATOR,
        "generator_version": VERSION,
        "variant": variant,
        "recording": copy.deepcopy(fixture["recording"]),
        "marker_timestamps": [{"id": marker["id"], "timestamp_ms": marker["timestamp_ms"]} for marker in fixture["markers"]],
        "content_fixture_sha256": hashlib.sha256(fixture_bytes).hexdigest(),
        "source_semantic_sha256": digest_json(fixture["markers"]),
        "initial_state": initial,
        "operations": operations,
        "final_state": session.snapshot(),
        "final_semantic_sha256": session.semantic_digest(),
        "commands": session.command_state(),
        "keyboard": {
            "focus_order": list(FOCUS_ORDER),
            "focus_help": copy.deepcopy(FOCUS_HELP),
            "bindings": {
                "PageUp/PageDown": "previous/next marker",
                "Home/End": "first/last marker while timeline has focus",
                "Alt+Left/Alt+Right": "pan without dragging",
                "Alt+Up/Alt+Down": "zoom out/in without dragging",
                "Ctrl+S or Ctrl+Return": "save the selected annotation explicitly",
                "Ctrl+Z": "undo one complete context snapshot",
                "Ctrl+Y or Ctrl+Shift+Z": "redo one complete context snapshot",
                "Ctrl+L": "switch persistent/anchored arrangement without resetting state",
                "F6": "cycle from actual Tk focus, not stale sidebar state",
            },
        },
        "evidence_limit": "Deterministic shared-model JSON and original SVG state proof only; not a native-window execution, real recording, physical measurement, screen-reader or independent-quality result.",
    }
    assert_report(report, fixture)
    return report


def assert_report(report, fixture):
    if not all(result["accepted"] for result in report["operations"]):
        raise AnnotationError("the canonical interaction script hit an unexpected collision")
    if report["final_state"]["selected_marker_id"] != "m-latch" or report["final_state"]["selected_timestamp_ms"] != 6750:
        raise AnnotationError("final selected marker or exact timestamp drifted")
    for operation in _operations(report, "pan") + _operations(report, "zoom"):
        before, after = operation["before"], operation["after"]
        if (before["selected_marker_id"], before["selected_timestamp_ms"]) != (after["selected_marker_id"], after["selected_timestamp_ms"]):
            raise AnnotationError("pan/zoom changed the selected marker or timestamp")
    latch_note = "Unsaved latch draft: compare both shoulders before saving."
    final = report["final_state"]
    drafts = {item["id"]: item["note"] for item in final["draft_markers"]}
    saved = {item["id"]: item["note"] for item in final["saved_markers"]}
    if drafts["m-latch"] != latch_note or final["dirty_marker_ids"] != ["m-latch"]:
        raise AnnotationError("uncommitted latch draft was lost or silently saved")
    original_relay = next(marker["note"] for marker in fixture["markers"] if marker["id"] == "m-relay")
    edited_relay = "Relay note saved during the repeated-detail pass."
    if saved["m-relay"] != edited_relay:
        raise AnnotationError("redo did not restore the explicitly saved relay annotation")
    undos, redos = _operations(report, "undo"), _operations(report, "redo")
    if len(undos) != 3 or len(redos) != 3:
        raise AnnotationError("complete undo/redo evidence is missing")
    if undos[0]["after"]["selected_marker_id"] != "m-relay" or undos[0]["after"]["focus"] != "save":
        raise AnnotationError("undo did not restore prior selection and focus")
    undone_save = {item["id"]: item["note"] for item in undos[1]["after"]["saved_markers"]}
    if undone_save["m-relay"] != original_relay or undos[1]["after"]["selected_timestamp_ms"] != 14125:
        raise AnnotationError("undo did not restore saved content and marker context")
    undone_draft = {item["id"]: item["note"] for item in undos[2]["after"]["draft_markers"]}
    if undone_draft["m-relay"] != original_relay or undos[2]["after"]["focus"] != "editor":
        raise AnnotationError("undo did not restore editor content and focus")
    if [item.get("restored_command") for item in undos] != ["select:m-latch", "save:m-relay", "draft:m-relay"]:
        raise AnnotationError("undo command order is not the actual inverse command stack")
    if [item.get("restored_command") for item in redos] != ["draft:m-relay", "save:m-relay", "select:m-latch"]:
        raise AnnotationError("redo command order drifted")
    select_relay = next(result for result in report["operations"] if result["operation"] == "select" and result["selected_marker_id"] == "m-relay")
    away_drafts = {item["id"]: item["note"] for item in select_relay["after"]["draft_markers"]}
    if away_drafts["m-latch"] != latch_note:
        raise AnnotationError("selecting another marker silently discarded the current draft")
    if report["commands"]["undo_depth"] != 8 or report["commands"]["redo_depth"] != 0:
        raise AnnotationError("command history was reset by navigation, layout or focus")
    for result in report["operations"]:
        if digest_json(result["before"]) != result["state_sha256_before"] or digest_json(result["after"]) != result["state_sha256_after"]:
            raise AnnotationError("operation hashes are stale relative to their complete snapshots")


def assert_structural_alternatives(primary, alternative):
    if primary["variant"] == alternative["variant"] or set((primary["variant"], alternative["variant"])) != set(VARIANTS):
        raise AnnotationError("persistent and anchored arrangements were not both exercised")
    if primary["content_fixture_sha256"] != alternative["content_fixture_sha256"] or primary["source_semantic_sha256"] != alternative["source_semantic_sha256"]:
        raise AnnotationError("annotation alternatives do not use the same recording fixture")
    if primary["final_semantic_sha256"] != alternative["final_semantic_sha256"]:
        raise AnnotationError("arrangements changed current semantic state")
    if primary["final_state"]["layout"] == alternative["final_state"]["layout"]:
        raise AnnotationError("non-structural alternative: editor arrangement did not change")
    for key in ("selected_marker_id", "selected_timestamp_ms", "viewport", "focus", "dirty_marker_ids", "saved_markers", "draft_markers"):
        if primary["final_state"][key] != alternative["final_state"][key]:
            raise AnnotationError(f"arrangements lost the same current {key}")
    if primary["commands"] != alternative["commands"]:
        raise AnnotationError("arrangement fragmented the shared command history")


def estimated_width(text, size):
    return sum(0.32 if char == " " else 0.80 if char in "MW@" else 0.62 for char in text) * size


def wrap_words(text, width, size):
    lines, current = [], ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if estimated_width(word, size) > width:
            raise AnnotationError(f"unbreakable annotation token exceeds {width}: {word}")
        if current and estimated_width(candidate, size) > width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines or [""]


def attrs(items):
    return " ".join(f"{key}={quoteattr(str(value))}" for key, value in items)


def text_node(x, y, text, size=16, width=None, semantic=None, extra=()):
    lines = wrap_words(text, width, size) if width else [text]
    data = [("x", x), ("y", y), ("font-family", "monospace"), ("font-size", size), ("fill", "#172321")]
    if semantic:
        data.append(("data-semantic-role", semantic))
    data.extend(extra)
    tspans = "".join(f'<tspan x="{x}" dy="{0 if index == 0 else int(size * 1.40)}">{escape(line)}</tspan>' for index, line in enumerate(lines))
    return f"<text {attrs(data)}>{tspans}</text>"


def render_state_svg(report):
    """Original model-state drawing; deliberately not a native screenshot."""
    variant = report["variant"]
    state = report["final_state"]
    recording = report["recording"]
    duration = recording["duration_ms"]
    if variant == "persistent-inspector":
        timeline = (40, 130, 760, 300)
        context_panel = (830, 130, 410, 300)
        editor_panel = (830, 460, 410, 280)
    else:
        timeline = (40, 130, 1200, 300)
        context_panel = (40, 460, 520, 280)
        editor_panel = (600, 460, 640, 280)
    lines = [
        '<svg xmlns="http&#x3A;//www.w3.org/2000/svg" width="1280" height="800" viewBox="0 0 1280 800" data-generator="helix-craft-annotation-core" data-state-kind="headless-not-native-capture" data-variant="' + variant + '">',
        "<title>Synthetic take: shared annotation context and command history</title>",
        "<desc>Original deterministic headless state proof. It is not a native-window capture or a real recording.</desc>",
        '<rect width="1280" height="800" fill="#eef1ed"/>',
        text_node(40, 46, "LATCH STUDY / SYNTHETIC TAKE 07", 24, semantic="recording-title"),
        text_node(40, 82, f"{variant}  /  {state['selected_marker_id']}  /  {state['selected_timecode']}  /  exact {state['selected_timestamp_ms']} ms", 18, semantic="selected-context", extra=(("data-timestamp-ms", state["selected_timestamp_ms"]), ("data-selected-marker", state["selected_marker_id"]))),
    ]
    for panel_id, rect in (("waveform-timeline", timeline), ("persistent-context", context_panel), ("annotation-editor", editor_panel)):
        x, y, w, h = rect
        lines.append(f'<rect id="{panel_id}" x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="#ffffff" stroke="#293f39" stroke-width="2"/>')
    tx, ty, tw, th = timeline
    plot_x, plot_y, plot_w, plot_h = tx + 24, ty + 64, tw - 48, 150
    points = []
    for index, value in enumerate(recording["samples"]):
        x = plot_x + index * plot_w / (len(recording["samples"]) - 1)
        y = plot_y + plot_h / 2 - value * (plot_h * 0.42 / 100)
        points.append(f"{x:.3f},{y:.3f}")
    lines.append(text_node(tx + 20, ty + 32, "NAVIGABLE OVERVIEW / arbitrary synthetic amplitude", 15, semantic="timeline-heading"))
    lines.append(f'<line x1="{plot_x}" y1="{plot_y + plot_h / 2}" x2="{plot_x + plot_w}" y2="{plot_y + plot_h / 2}" stroke="#a7b3ae" stroke-width="2"/>')
    lines.append(f'<polyline data-waveform-samples="256" points="{" ".join(points)}" fill="none" stroke="#315e57" stroke-width="2" stroke-linejoin="round"/>')
    view = state["viewport"]
    vx = plot_x + view["start_ms"] / duration * plot_w
    vw = view["span_ms"] / duration * plot_w
    lines.append(f'<rect id="active-viewport" x="{vx:.3f}" y="{plot_y - 8}" width="{vw:.3f}" height="{plot_h + 16}" fill="none" stroke="#bb5b36" stroke-width="4" data-center-ms="{view["center_ms"]}" data-span-ms="{view["span_ms"]}"/>')
    # Timestamps are immutable fixture source data stored separately from editable copy.
    for marker in report["marker_timestamps"]:
        marker_id, timestamp = marker["id"], marker["timestamp_ms"]
        x = plot_x + timestamp / duration * plot_w
        selected = marker_id == state["selected_marker_id"]
        lines.append(f'<g data-marker-id="{marker_id}" data-timestamp-ms="{timestamp}" data-selected="{str(selected).lower()}"><line x1="{x:.3f}" y1="{plot_y - 12}" x2="{x:.3f}" y2="{plot_y + plot_h + 18}" stroke="{"#bb5b36" if selected else "#61736d"}" stroke-width="{5 if selected else 2}"/><circle cx="{x:.3f}" cy="{plot_y - 12}" r="{7 if selected else 4}" fill="{"#bb5b36" if selected else "#61736d"}"/></g>')
    lines.append(text_node(tx + 20, ty + th - 26, f"viewport {view['start_ms']}–{view['end_ms']} ms / selection stays {state['selected_timecode']}", 15, semantic="viewport-context"))
    cx, cy, cw, ch = context_panel
    lines.append(text_node(cx + 20, cy + 34, "CURRENT CONTEXT / persistent", 16, semantic="context-heading"))
    drafts = {item["id"]: item for item in state["draft_markers"]}
    saved = {item["id"]: item for item in state["saved_markers"]}
    selected = state["selected_marker_id"]
    lines.append(text_node(cx + 20, cy + 72, drafts[selected]["label"], 22, width=cw - 40, semantic="selected-label"))
    lines.append(text_node(cx + 20, cy + 124, f"{format_time(state['selected_timestamp_ms'])} / {state['selected_timestamp_ms']} ms / dirty={selected in state['dirty_marker_ids']}", 15, width=cw - 40, semantic="timestamp-and-draft-state"))
    lines.append(text_node(cx + 20, cy + 176, saved[selected]["note"], 14, width=cw - 40, semantic="saved-note"))
    ex, ey, ew, eh = editor_panel
    lines.append(text_node(ex + 20, ey + 32, f"EDIT DRAFT / focus={state['focus']}", 16, semantic="editor-heading", extra=(("data-focus-target", state["focus"]),)))
    lines.append(text_node(ex + 20, ey + 70, drafts[selected]["note"], 14, width=ew - 40, semantic="draft-note"))
    commands = report["commands"]
    lines.append(text_node(ex + 20, ey + 156, f"UNDO {commands['undo_depth']} / REDO {commands['redo_depth']} / shared stack", 15, semantic="command-depth", extra=(("data-undo-depth", commands["undo_depth"]), ("data-redo-depth", commands["redo_depth"]))))
    lines.append(text_node(ex + 20, ey + 190, " → ".join(commands["undo_commands"][-3:]), 12, width=ew - 40, semantic="command-tail"))
    lines.append(text_node(40, 780, "KEYS PageUp/PageDown select · Alt+arrows pan/zoom · Ctrl+S save · Ctrl+Z/Y undo/redo · Ctrl+L layout · F6 focus", 13, semantic="keyboard-hints"))
    lines.append("</svg>")
    return "\n".join(lines) + "\n"


def inspect_state_svg(raw, report):
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        raise AnnotationError(f"state SVG is not parseable: {exc}") from exc
    if root.get("data-state-kind") != "headless-not-native-capture" or root.get("data-variant") != report["variant"]:
        raise AnnotationError("state proof kind or arrangement drifted")
    if root.findall(f".//{{{SVG_NS}}}foreignObject") or root.findall(f".//{{{SVG_NS}}}image"):
        raise AnnotationError("generated foreign objects or captures cannot replace the original state drawing")
    state = report["final_state"]
    selected = root.find(f".//{{{SVG_NS}}}g[@data-marker-id='{state['selected_marker_id']}']")
    if selected is None or selected.get("data-selected") != "true" or int(selected.get("data-timestamp-ms")) != state["selected_timestamp_ms"]:
        raise AnnotationError("selected marker/timestamp proof drift")
    if root.find(f".//{{{SVG_NS}}}polyline").get("data-waveform-samples") != "256":
        raise AnnotationError("synthetic waveform evidence drift")
    for role, expected in (("selected-context", f"{state['selected_timecode']}"), ("draft-note", "Unsaved latch draft"), ("command-depth", f"UNDO {report['commands']['undo_depth']}")):
        nodes = root.findall(f".//{{{SVG_NS}}}text[@data-semantic-role='{role}']")
        text = " ".join("".join(node.itertext()) for node in nodes)
        if expected not in text:
            raise AnnotationError(f"{role} visible state differs from the current model")
    depth = root.find(f".//{{{SVG_NS}}}text[@data-semantic-role='command-depth']")
    if int(depth.get("data-undo-depth")) != report["commands"]["undo_depth"] or int(depth.get("data-redo-depth")) != report["commands"]["redo_depth"]:
        raise AnnotationError("command history proof differs from the actual stack")
    focus = root.find(f".//{{{SVG_NS}}}text[@data-semantic-role='editor-heading']")
    if focus.get("data-focus-target") != state["focus"]:
        raise AnnotationError("focus proof differs from the current model")
    view = root.find(f".//{{{SVG_NS}}}rect[@id='active-viewport']")
    if int(view.get("data-center-ms")) != state["viewport"]["center_ms"] or int(view.get("data-span-ms")) != state["viewport"]["span_ms"]:
        raise AnnotationError("viewport context proof drift")
    return root


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, default=Path(__file__).resolve().with_name("fixture.json"))
    parser.add_argument("--variant", choices=VARIANTS, default="persistent-inspector")
    parser.add_argument("--format", choices=("json", "svg"), default="json")
    parser.add_argument("--normalized", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        fixture, raw_fixture = read_fixture(args.fixture)
        report = run_report(fixture, raw_fixture, args.variant)
        if args.format == "json":
            if args.normalized:
                parser.error("--normalized applies only to SVG output")
            payload = canonical_json(report)
        else:
            raw_svg = render_state_svg(report)
            inspect_state_svg(raw_svg, report)
            payload = canonical_xml(raw_svg) if args.normalized else raw_svg
        args.output.parent.mkdir(parents=True, exist_ok=True)
        temporary = args.output.with_name(args.output.name + ".tmp")
        temporary.write_text(payload, encoding="utf-8")
        temporary.replace(args.output)
    except (AnnotationError, OSError) as exc:
        parser.exit(2, f"annotation core error: {exc}\n")


if __name__ == "__main__":
    main()
