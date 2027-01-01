#!/usr/bin/env python3
"""Opt-in real Tk widget/action/capture check on the current local display."""

import argparse
import copy
import hashlib
import importlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tkinter as tk

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import core
import native


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-root", type=Path, required=True)
    args = parser.parse_args()
    args.output_root.mkdir(parents=True, exist_ok=True)
    lock = json.loads((HERE / "dependencies.lock.json").read_text(encoding="utf-8"))
    expected_python = next(item["version"] for item in lock["dependencies"] if item["name"] == "cpython")
    expected_tk = next(item["version"] for item in lock["dependencies"] if item["name"] == "tkinter-tcl-tk")
    if platform.python_version() != expected_python:
        raise RuntimeError(f"optional native lock mismatch: Python {platform.python_version()} != {expected_python}")
    image_module = importlib.import_module("PIL.Image")
    image_version = importlib.import_module("PIL").__version__
    capture_tool = shutil.which("import")
    if not capture_tool:
        raise RuntimeError("optional ImageMagick import command is unavailable")
    capture_tool_version = subprocess.run([capture_tool, "-version"], capture_output=True, text=True, timeout=10, check=True).stdout.splitlines()[0]
    app = native.SceneController()
    observed_tk = app.tk.call("info", "patchlevel")
    if observed_tk != expected_tk:
        app.destroy()
        raise RuntimeError(f"optional native lock mismatch: Tcl/Tk {observed_tk} != {expected_tk}")
    steps = []
    captures = []
    try:
        app.withdraw()  # map only this own window explicitly below
        app.deiconify()
        app.geometry("1440x1100+40+10")
        app.update_idletasks()
        app.update()
        expected = core.initial_state(app.fixture)

        def assert_state(label, source=None):
            if app.state != expected:
                raise AssertionError(f"{label}: native state differs from core\nNative: {app.state}\nCore: {expected}")
            if source is not None and app.native_observations[-1]["source"] != source:
                raise AssertionError(f"{label}: wrong native action source {app.native_observations[-1]}")
            steps.append({"step_id": label, "state": copy.deepcopy(app.state), "core_equal": True, "native_source": app.native_observations[-1]["source"] if app.native_observations else "initial"})

        def pump():
            app.update_idletasks()
            app.update()

        def key(name, keysym):
            app.focus_force()
            app.event_generate(name, keysym=keysym)
            pump()

        def capture(name, directed=False):
            pump()
            x, y = app.winfo_rootx(), app.winfo_rooty()
            width, height = app.winfo_width(), app.winfo_height()
            if width < 850 or height < 620:
                raise AssertionError(f"native window was not actually mapped at required size: {width}x{height}")
            path = args.output_root / name
            completed = subprocess.run([capture_tool, "-display", os.environ.get("DISPLAY", ":0"), "-window", str(app.winfo_id()), str(path)], capture_output=True, text=True, timeout=15, check=False)
            if completed.returncode or not path.is_file() or path.stat().st_size == 0:
                raise RuntimeError(f"actual native window capture failed: {completed.stderr.strip()}")
            with image_module.open(path) as captured:
                image = captured.convert("RGB")
                image.load()
            if not directed:
                captures.append({"path": path.name, "sha256": digest(path), "window_bbox": [x, y, x + width, y + height], "pixel_size": list(image.size), "center_pixel": list(image.getpixel((width // 2, height // 2)))[:3]})
            return path

        assert_state("actual-tk-window-and-widgets", None)
        capture("native-overview.png")
        app.nametowidget(str(app.view_controls) + ".view_flow").invoke()
        pump()
        expected = core.apply_event(app.fixture, expected, {"type": "select_view", "view": "flow"})
        assert_state("view-radiobutton-invoke", "view_radiobutton")
        key("<KeyPress-Right>", "Right")
        expected = core.apply_event(app.fixture, expected, {"type": "key_orbit", "key": "Right"})
        assert_state("keyboard-right", "keyboard")
        key("<KeyPress-Up>", "Up")
        expected = core.apply_event(app.fixture, expected, {"type": "key_orbit", "key": "Up"})
        assert_state("keyboard-up", "keyboard")
        key("<KeyPress-plus>", "plus")
        expected = core.apply_event(app.fixture, expected, {"type": "zoom", "steps": 1})
        assert_state("keyboard-zoom", "keyboard_or_command")
        app.nametowidget(str(app.quality_controls) + ".quality_detail").invoke()
        pump()
        expected = core.apply_event(app.fixture, expected, {"type": "select_quality", "quality": "detail"})
        assert_state("quality-detail-radiobutton", "quality_radiobutton")
        capture("native-flow-detail.png")
        app.scene_viewport.event_generate("<ButtonPress-1>", x=300, y=180)
        pump()
        expected = core.apply_event(app.fixture, expected, {"type": "pointer_begin", "x": 300, "y": 180})
        assert_state("pointer-press", "pointer")
        app.scene_viewport.event_generate("<B1-Motion>", x=304, y=182)
        pump()
        expected = core.apply_event(app.fixture, expected, {"type": "pointer_drag", "dx": 4, "dy": 2})
        assert_state("pointer-motion", "pointer")
        app.nametowidget(str(app.quality_controls) + ".quality_draft").invoke()
        pump()
        expected = core.apply_event(app.fixture, expected, {"type": "select_quality", "quality": "draft"})
        assert_state("quality-interrupts-real-pointer-gesture", "quality_radiobutton")
        if app.state["interruption"] != "quality-change-cancelled-pointer" or app.state["gesture"] is not None:
            raise AssertionError("real quality widget did not cancel the pointer gesture")
        before_release = copy.deepcopy(app.state)
        app.scene_viewport.event_generate("<ButtonRelease-1>", x=304, y=182)
        pump()
        expected = core.apply_event(app.fixture, expected, {"type": "pointer_end"})
        if app.state != before_release or app.state != expected:
            raise AssertionError("release after interrupted gesture was not a deterministic no-op")
        assert_state("interrupted-pointer-release", "pointer")
        key("<KeyPress-Left>", "Left")
        expected = core.apply_event(app.fixture, expected, {"type": "key_orbit", "key": "Left"})
        assert_state("keyboard-left-after-interruption", "keyboard")
        key("<KeyPress-minus>", "minus")
        expected = core.apply_event(app.fixture, expected, {"type": "zoom", "steps": -1})
        assert_state("keyboard-zoom-out", "keyboard_or_command")
        app.nametowidget(str(app.view_controls) + ".view_service").invoke()
        pump()
        expected = core.apply_event(app.fixture, expected, {"type": "select_view", "view": "service"})
        assert_state("service-radiobutton", "view_radiobutton")
        app.scene_viewport.event_generate("<ButtonPress-1>", x=310, y=185)
        pump()
        expected = core.apply_event(app.fixture, expected, {"type": "pointer_begin", "x": 310, "y": 185})
        assert_state("service-pointer-press", "pointer")
        app.scene_viewport.event_generate("<B1-Motion>", x=316, y=187)
        pump()
        expected = core.apply_event(app.fixture, expected, {"type": "pointer_drag", "dx": 6, "dy": 2})
        assert_state("service-pointer-motion", "pointer")
        app.scene_viewport.event_generate("<ButtonRelease-1>", x=316, y=187)
        pump()
        expected = core.apply_event(app.fixture, expected, {"type": "pointer_end"})
        assert_state("service-pointer-release", "pointer")
        app.nametowidget(str(app.quality_controls) + ".quality_balanced").invoke()
        pump()
        expected = core.apply_event(app.fixture, expected, {"type": "select_quality", "quality": "balanced"})
        assert_state("balanced-service-radiobutton", "quality_radiobutton")
        expected_recorded = core.run_trace(app.fixture, app.events)
        actual_events = [row["event"] for row in app.trace[1:]]
        actual_states = [row["state"] for row in app.trace]
        if actual_events != app.events or actual_states != [row["state"] for row in expected_recorded]:
            raise AssertionError("full native widget trace differs from the bundled command input trace")
        recorded_trace_equivalence = {"input_event_count": len(app.events), "identical_events": True, "identical_normalized_states": True, "final_revision": app.state["revision"]}
        capture("native-service.png")
        app.command_variable.set("view flow")
        app.execute_button.invoke()
        pump()
        expected = core.apply_event(app.fixture, expected, {"type": "select_view", "view": "flow"})
        assert_state("actual-command-entry-run-button", "command_entry")

        # Real editable-field regression: text keys must not dispatch global scene shortcuts.
        app.focus_force()
        app.reset_scene()
        pump()
        expected = core.initial_state(app.fixture)
        assert_state("regression-reset-outside-entry")
        for widget, selected, event_name in ((app.view_controls, "flow", "select_view"), (app.quality_controls, "detail", "select_quality"), (app.view_controls, "service", "select_view"), (app.quality_controls, "detail", "select_quality")):
            group = widget
            prefix = "view_" if group is app.view_controls else "quality_"
            app.nametowidget(str(group) + "." + prefix + selected).invoke()
            pump()
            expected = core.apply_event(app.fixture, expected, {"type": event_name, "view" if event_name == "select_view" else "quality": selected})
        assert_state("regression-service-detail-revision-4")
        before_typing = copy.deepcopy(app.state)
        before_trace = copy.deepcopy(app.trace)
        before_observations = len(app.native_observations)
        before_buffer = app.command_variable.get()
        if before_buffer:
            raise AssertionError("command entry was not cleared for the typing regression")

        def entry_key(keysym, sequence="<KeyPress>"):
            app.command_entry.focus_set()
            app.command_entry.event_generate(sequence, keysym=keysym)
            pump()
            if app.state != before_typing or app.trace != before_trace or len(app.native_observations) != before_observations:
                raise AssertionError(f"entry key {keysym} modified scene state instead of only editing text")

        for text, keysyms in (("r123+-", ("r", "1", "2", "3", "plus", "minus")),):
            for keysym in keysyms:
                entry_key(keysym)
            if app.command_variable.get() != text:
                raise AssertionError(f"real Tk text insertion differs: {app.command_variable.get()!r} != {text!r}")
        app.command_variable.set("")
        for keysym in ("q", "u", "a", "l", "i", "t", "y", "space", "1", "plus", "minus"):
            entry_key(keysym)
        if app.command_variable.get() != "quality 1+-":
            raise AssertionError("quality shortcut/plus/minus did not remain literal command text")
        entry_key("Home", "<Home>")
        entry_key("Delete", "<Delete>")
        if app.command_variable.get() != "uality 1+-":
            raise AssertionError("Home/Delete did not perform ordinary Entry editing")
        entry_key("Home", "<Home>")
        entry_key("q")
        entry_key("End", "<End>")
        entry_key("BackSpace", "<BackSpace>")
        entry_key("BackSpace", "<BackSpace>")
        entry_key("Left", "<Left>")
        entry_key("Right", "<Right>")
        if app.command_variable.get() != "quality 1" or app.quality_variable.get() != "detail" or app.view_variable.get() != "service":
            raise AssertionError("text buffer, quality or view changed while using Entry editing keys")
        capture("native-entry-guard.png", directed=True)
        after_typing = {"text": app.command_variable.get(), "state": copy.deepcopy(app.state), "trace_length": len(app.trace), "focus": str(app.focus_get())}
        if after_typing["state"] != before_typing or after_typing["trace_length"] != len(before_trace):
            raise AssertionError("real text entry changed scene revision/state")
        entry_key("End", "<End>")
        entry_key("BackSpace", "<BackSpace>")
        for keysym in ("d", "r", "a", "f", "t"):
            entry_key(keysym)
        if app.command_variable.get() != "quality draft":
            raise AssertionError("real editing did not produce the documented quality-draft command")
        app.execute_button.invoke()
        pump()
        expected = core.apply_event(app.fixture, expected, {"type": "select_quality", "quality": "draft"})
        assert_state("explicit-run-after-r1213-editing", "command_entry")
        after_run = {"state": copy.deepcopy(app.state), "text": app.command_variable.get()}
        if after_run["state"]["quality"] != "draft" or after_run["state"]["revision"] != 5 or after_run["text"]:
            raise AssertionError("explicit command Run did not produce the intended quality transition")
        app.command_variable.set("right")
        app.command_entry.focus_set()
        command_before_arrows = copy.deepcopy(app.state)
        app.command_entry.event_generate("<Right>")
        pump()
        if app.state != command_before_arrows or app.command_variable.get() != "right":
            raise AssertionError("Right in entry orbited scene instead of moving the text cursor")
        app.execute_button.invoke()
        pump()
        expected = core.apply_event(app.fixture, expected, {"type": "key_orbit", "key": "Right"})
        assert_state("explicit-right-command-after-guard", "command_entry")
        after_right = {"state": copy.deepcopy(app.state), "text": app.command_variable.get()}
        app.scene_viewport.focus_set()
        app.event_generate("<Key-r>")
        pump()
        expected = core.apply_event(app.fixture, expected, {"type": "reset"})
        assert_state("global-r-still-works-outside-entry")
        app.event_generate("<Key-3>")
        pump()
        expected = core.apply_event(app.fixture, expected, {"type": "select_quality", "quality": "detail"})
        assert_state("global-quality-still-works-outside-entry")
        app.event_generate("<Key-plus>")
        pump()
        expected = core.apply_event(app.fixture, expected, {"type": "zoom", "steps": 1})
        assert_state("global-plus-still-works-outside-entry")
        app.event_generate("<Key-Right>")
        pump()
        expected = core.apply_event(app.fixture, expected, {"type": "key_orbit", "key": "Right"})
        assert_state("global-arrow-still-works-outside-entry")
        entry_regression = {
            "before": before_typing,
            "after_typing": after_typing,
            "after_explicit_run": after_run,
            "after_right_command": after_right,
            "final_outside_shortcuts": copy.deepcopy(app.state),
            "unchanged_while_typing": True,
            "literal_shortcut_text_verified": ["r", "1", "2", "3", "+", "-"],
            "editing_keys_verified": ["Left", "Right", "Home", "End", "Delete", "BackSpace", "space"],
            "trace_events_before_explicit_run": len(before_trace),
            "scene_actions_unchanged_until_run": True,
            "directed_capture": "native-entry-guard.png",
        }
        steps.append({"step_id": "real-entry-shortcut-guard", "state": before_typing, "text_after_editing": "quality 1", "no_scene_events_until_explicit_run": True})
        report = {
            "schema": "calder-native-runtime/v1", "evidence_version": "1.1.0", "result": "pass",
            "claim_boundary": "Actual local Tk widget callbacks and X11 window captures; not an accessibility, other-platform or performance certification.",
            "runtime": {"python": platform.python_version(), "python_executable_sha256": digest(sys.executable), "tk_patchlevel": app.tk.call("info", "patchlevel"), "tkinter_version": tk.TkVersion, "pillow_version": image_version, "capture_tool": capture_tool, "capture_tool_version": capture_tool_version, "display": app.winfo_screen(), "window_class": app.winfo_class(), "platform": platform.platform()},
            "dependency_lock_sha256": digest(HERE / "dependencies.lock.json"),
            "native_source_sha256": digest(HERE / "native.py"), "core_source_sha256": digest(HERE / "core.py"),
            "actual_widgets": {"root": str(app), "scene_viewport": str(app.scene_viewport), "view_controls": str(app.view_controls), "quality_controls": str(app.quality_controls), "command_entry": str(app.command_entry), "execute_button": str(app.execute_button)},
            "bound_action_counts": {source: sum(1 for item in app.native_observations if item["source"] == source) for source in sorted({item["source"] for item in app.native_observations})},
            "steps": steps, "captures": captures, "recorded_trace_equivalence": recorded_trace_equivalence, "entry_regression": entry_regression,
            "negative_observations": {"quality_interrupts_active_gesture": True, "release_after_interrupt_noop": True},
        }
        (args.output_root / "native-runtime.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps({"state": "pass", "widget_actions": len(app.native_observations), "captures": len(captures), "capture_semantics_checked_externally": False}))
    finally:
        app.destroy()


if __name__ == "__main__":
    main()
