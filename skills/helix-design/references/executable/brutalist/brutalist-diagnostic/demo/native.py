#!/usr/bin/env python3
"""Original native Tkinter diagnostic shell; shared state stays in core.py."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

# The shell is also run without -B by the shared optional-check interface.
# Never mutate an installed package merely by importing its shared model.
sys.dont_write_bytecode = True

import core

HERE = Path(__file__).resolve().parent
FIXTURE_PATH = HERE / "fixture.json"
MAIN_FLOW = (
    "event-tree", "event-detail", "select-event", "acknowledge", "recheck",
    "next-open", "toggle-layout", "cycle-focus", "announce",
)
CAPTURE_TOOL_VERSION = "ImageMagick 7.1.2-39 Q16-HDRI"


class DiagnosticShell(tk.Frame):
    """Native widgets and keyboard actions backed by core.DiagnosticSession."""

    def __init__(self, master, fixture_path=FIXTURE_PATH, variant="raw-flow"):
        super().__init__(master, background="#f4f4f0", padx=10, pady=10)
        self.master = master
        self.fixture, self.fixture_bytes = core.read_fixture(fixture_path)
        self.session = core.DiagnosticSession(self.fixture)
        self.variant = variant
        self.node_to_event = {}
        self.last_result = None
        self.pack(fill="both", expand=True)
        master.title("Bench 04 / explicit diagnostic state")
        master.geometry("1560x940+24+24")
        master.minsize(1100, 700)
        self._style_widgets()
        self._build_widgets()
        self._bind_keyboard()
        self._populate_tree()
        self.select_event("air-feed", move_focus=False)
        self.event_tree.focus_set()

    def _style_widgets(self):
        style = ttk.Style(self)
        # The built-in clam theme is a Tk adapter resource, not a borrowed asset.
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure("Treeview", font=("TkFixedFont", 9), rowheight=26, borderwidth=1)
        style.configure("Treeview.Heading", font=("TkFixedFont", 10, "bold"), borderwidth=1)
        style.configure("TButton", font=("TkDefaultFont", 11), padding=7)
        style.map("TButton", foreground=[("disabled", "#555555")])
        style.configure("TLabel", background="#f4f4f0", foreground="#161616")
        style.configure("Heading.TLabel", font=("TkFixedFont", 16, "bold"))
        style.configure("State.TLabel", font=("TkFixedFont", 11))

    def _build_widgets(self):
        heading = ttk.Label(self, text="BENCH 04 / AIR LOOP", style="Heading.TLabel")
        heading.grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(
            self,
            text="OFFLINE SIMULATION / stored readings only / no actuator or device connection",
            style="State.TLabel",
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 10))
        self.event_tree = ttk.Treeview(
            self,
            columns=("state", "reading", "expected"),
            show="tree headings",
            selectmode="browse",
            takefocus=1,
        )
        self.event_tree.heading("#0", text="EVENT / CONDITION")
        self.event_tree.heading("state", text="STATE")
        self.event_tree.heading("reading", text="READING")
        self.event_tree.heading("expected", text="EXPECTED")
        self.event_tree.column("#0", width=240, minwidth=210, stretch=True)
        self.event_tree.column("state", width=150, minwidth=142, stretch=False)
        self.event_tree.column("reading", width=160, minwidth=150, stretch=False)
        self.event_tree.column("expected", width=184, minwidth=170, stretch=True)
        self.event_tree.grid(row=2, column=0, rowspan=3, sticky="nsew", padx=(0, 10))
        event_scroll = ttk.Scrollbar(self, orient="vertical", command=self.event_tree.yview)
        event_scroll.grid(row=2, column=0, rowspan=3, sticky="nse", padx=(0, 10))
        event_horizontal = ttk.Scrollbar(self, orient="horizontal", command=self.event_tree.xview)
        event_horizontal.grid(row=5, column=0, sticky="ew", padx=(0, 10), pady=(4, 0))
        self.event_tree.configure(yscrollcommand=event_scroll.set, xscrollcommand=event_horizontal.set)
        self.event_tree.bind("<<TreeviewSelect>>", self._on_tree_select)

        inspector = ttk.LabelFrame(self, text="EVENT DETAIL / no hidden meaning", padding=6)
        inspector.grid(row=2, column=1, sticky="nsew")
        self.event_detail = tk.Text(
            inspector, width=52, height=17, wrap="word", takefocus=1,
            font=("TkFixedFont", 11), background="white", foreground="#161616",
            relief="solid", borderwidth=1, padx=8, pady=8,
        )
        self.event_detail.pack(fill="both", expand=True)

        action_frame = ttk.LabelFrame(self, text="LEGAL ACTIONS / current state wins", padding=6)
        action_frame.grid(row=3, column=1, sticky="ew", pady=(10, 0))
        self.acknowledge_button = ttk.Button(
            action_frame, text="Acknowledge  Alt+A", command=self.acknowledge, takefocus=1,
        )
        self.acknowledge_button.grid(row=0, column=0, sticky="ew", padx=(0, 4))
        self.recheck_button = ttk.Button(
            action_frame, text="Recheck stored probe  Alt+R", command=self.recheck, takefocus=1,
        )
        self.recheck_button.grid(row=0, column=1, sticky="ew", padx=4)
        self.next_open_button = ttk.Button(
            action_frame, text="Next open  Alt+N", command=self.next_open, takefocus=1,
        )
        self.next_open_button.grid(row=1, column=0, sticky="ew", padx=(0, 4), pady=(6, 0))
        self.toggle_layout_button = ttk.Button(
            action_frame, text="Toggle hierarchy  Alt+G", command=self.toggle_layout, takefocus=1,
        )
        self.toggle_layout_button.grid(row=1, column=1, sticky="ew", padx=4, pady=(6, 0))
        action_frame.columnconfigure(0, weight=1)
        action_frame.columnconfigure(1, weight=1)

        announce_frame = ttk.LabelFrame(self, text="ANNOUNCE / including rejected actions", padding=6)
        announce_frame.grid(row=4, column=1, sticky="nsew", pady=(10, 0))
        self.announce = tk.Text(
            announce_frame, width=52, height=7, wrap="word", takefocus=1,
            font=("TkFixedFont", 11), background="white", foreground="#161616",
            relief="solid", borderwidth=1, padx=8, pady=8,
        )
        self.announce.pack(fill="both", expand=True)
        ttk.Label(
            self,
            text="KEYS: Up/Down select · Left/Right disclose · Enter activates · F6 moves through tree, detail, actions and announcement · detail scrolls with keyboard · no drag path",
            style="State.TLabel", wraplength=1360,
        ).grid(row=6, column=0, columnspan=2, sticky="w", pady=(10, 0))
        self.columnconfigure(0, weight=3)
        self.columnconfigure(1, weight=2)
        self.rowconfigure(2, weight=3)
        self.rowconfigure(4, weight=1)

    def _bind_keyboard(self):
        self.master.bind_all("<Alt-a>", lambda event: self._keyboard(self.acknowledge))
        self.master.bind_all("<Alt-A>", lambda event: self._keyboard(self.acknowledge))
        self.master.bind_all("<Alt-r>", lambda event: self._keyboard(self.recheck))
        self.master.bind_all("<Alt-R>", lambda event: self._keyboard(self.recheck))
        self.master.bind_all("<Alt-n>", lambda event: self._keyboard(self.next_open))
        self.master.bind_all("<Alt-N>", lambda event: self._keyboard(self.next_open))
        self.master.bind_all("<Alt-g>", lambda event: self._keyboard(self.toggle_layout))
        self.master.bind_all("<Alt-G>", lambda event: self._keyboard(self.toggle_layout))
        self.master.bind_all("<F6>", lambda event: self._keyboard(self.cycle_focus))

    def _keyboard(self, action):
        action()
        return "break"

    def _populate_tree(self):
        self.event_tree.delete(*self.event_tree.get_children())
        self.node_to_event = {}
        for node in self.session.topology(self.variant):
            parent = node["parent"] or ""
            if node["kind"] == "group":
                self.event_tree.insert(parent, "end", iid=node["id"], text=node["label"], values=("", "", ""), open=True)
                continue
            event = self.session.events[node["event_id"]]
            self.event_tree.insert(
                parent, "end", iid=node["id"], text=event["id"],
                values=(event["state"].upper(), event["reading"], event["expected"]),
            )
            self.node_to_event[node["id"]] = event["id"]

    def _on_tree_select(self, _event=None):
        selected = self.event_tree.selection()
        if not selected or selected[0] not in self.node_to_event:
            return
        event_id = self.node_to_event[selected[0]]
        # Programmatic selection_set emits the same virtual event. Ignore an
        # already-current row so updating the view cannot recursively select it.
        if self.session.selected == event_id:
            return
        self.select_event(event_id, move_focus=False)

    def select_event(self, event_id, move_focus=True):
        result = self.session.apply({"op": "select", "event_id": event_id})
        self.last_result = result
        node_id = f"event-{event_id}"
        if self.event_tree.exists(node_id):
            if self.event_tree.selection() != (node_id,):
                self.event_tree.selection_set(node_id)
            self.event_tree.focus(node_id)
            self.event_tree.see(node_id)
        self._refresh()
        if move_focus:
            self.event_tree.focus_set()
        return result

    def _set_readonly(self, widget, value):
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", value)
        widget.configure(state="disabled")

    def _refresh(self):
        selected = self.session.selected
        if selected:
            event = self.session.events[selected]
            detail = (
                f"ID: {selected} / STATE: {event['state'].upper()}\n"
                f"READING: {event['reading']} / EXPECTED: {event['expected']}\n"
                f"{event['title']} / STORED PROBE: {event['probe_result'].upper()}\n\n"
                f"CONDITION / {event['detail']}\n"
                f"NEXT ACTION / {event['next_action']}"
            )
        else:
            detail = "Select a stored event. All conditions remain available to keyboard navigation."
        self._set_readonly(self.event_detail, detail)
        self._set_readonly(self.announce, self.session.announcement)
        selected_state = self.session.events[selected]["state"] if selected else None
        self.acknowledge_button.state(["!disabled"] if selected_state == "open" else ["disabled"])
        self.recheck_button.state(["!disabled"] if selected_state == "acknowledged" else ["disabled"])
        # A resolved event still has a visible disabled acknowledgement action,
        # so its model collision is explicitly observable by invoking the command.
        for node_id, event_id in self.node_to_event.items():
            event = self.session.events[event_id]
            self.event_tree.item(node_id, values=(event["state"].upper(), event["reading"], event["expected"]))

    def _apply_action(self, operation):
        result = self.session.apply({"op": operation})
        self.last_result = result
        if operation == "next-open" and result["accepted"]:
            node_id = f"event-{self.session.selected}"
            if self.event_tree.selection() != (node_id,):
                self.event_tree.selection_set(node_id)
            self.event_tree.focus(node_id)
            self.event_tree.see(node_id)
        # Disabled native buttons cannot be clicked again. Keyboard shortcuts
        # still route through the model and expose invalid-transition collisions.
        self._refresh()
        self._set_focus(result["focus"])
        return result

    def _set_focus(self, target):
        widgets = {
            "event-tree": self.event_tree,
            "event-detail": self.event_detail,
            "acknowledge": self.acknowledge_button,
            "recheck": self.recheck_button,
            "next-open": self.next_open_button,
            "toggle-layout": self.toggle_layout_button,
            "announce": self.announce,
        }
        widgets[target].focus_set()

    def acknowledge(self):
        if self.session.selected is None:
            return None
        return self._apply_action("acknowledge")

    def recheck(self):
        if self.session.selected is None:
            return None
        return self._apply_action("recheck")

    def next_open(self):
        return self._apply_action("next-open")

    def toggle_layout(self):
        self.variant = "grouped-disclosure" if self.variant == "raw-flow" else "raw-flow"
        self._populate_tree()
        node_id = f"event-{self.session.selected}"
        self.event_tree.selection_set(node_id)
        self.event_tree.focus(node_id)
        self.session.announcement = (
            f"Structure is {self.variant}. Event order, states, selection and seven-stop focus order are unchanged."
        )
        self.session.focus = "toggle-layout"
        self._refresh()
        self.toggle_layout_button.focus_set()

    def cycle_focus(self):
        order = self.fixture["focus_order"]
        current = self.session.focus
        target = order[(order.index(current) + 1) % len(order)] if current in order else order[0]
        result = self.session.apply({"op": "focus", "target": target})
        self.last_result = result
        self._refresh()
        self._set_focus(target)
        return result

    def focused_target(self):
        focused = self.master.focus_get()
        mapping = {
            str(self.event_tree): "event-tree",
            str(self.event_detail): "event-detail",
            str(self.acknowledge_button): "acknowledge",
            str(self.recheck_button): "recheck",
            str(self.next_open_button): "next-open",
            str(self.toggle_layout_button): "toggle-layout",
            str(self.announce): "announce",
        }
        return mapping.get(str(focused)), str(focused)


def _key(shell, target, sequence):
    """Generate a native Tk key event and let the real event dispatcher run it."""
    widget = {
        "event-tree": shell.event_tree,
        "recheck": shell.recheck_button,
        "next-open": shell.next_open_button,
        "toggle-layout": shell.toggle_layout_button,
        "announce": shell.announce,
    }[target]
    widget.focus_set()
    shell.master.update_idletasks()
    shell.master.update()
    widget.event_generate(sequence)
    shell.master.update_idletasks()
    shell.master.update()


def _png_size(path):
    data = Path(path).read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n" or len(data) < 24:
        raise AssertionError("native capture is not a nonempty PNG")
    return list(struct.unpack(">II", data[16:24]))


def run_smoke(root, variant, output_root):
    output_root.mkdir(parents=True, exist_ok=True)
    shell = DiagnosticShell(root, variant=variant)
    root.update_idletasks()
    root.update()
    records = []
    tree_font = tkfont.Font(root=root, font=ttk.Style(shell).lookup("Treeview", "font"))
    column_measurements = {}
    for column in ("#0", "state", "reading", "expected"):
        values = [
            shell.event_tree.set(item, column) if column != "#0" else shell.event_tree.item(item, "text")
            for item in shell.node_to_event
        ]
        measured = max(tree_font.measure(value) for value in values)
        allotted = int(shell.event_tree.column(column, "width"))
        if measured + 10 > allotted:
            raise AssertionError(f"native {column} cells cannot contain source text: measured {measured}, allotted {allotted}")
        column_measurements[column] = {"widest_source_px": measured, "column_px": allotted, "padding_guard_px": 10}
    selected = shell.session.events[shell.session.selected]
    detail_text = shell.event_detail.get("1.0", "end-1c")
    for field in ("title", "reading", "expected", "detail", "next_action"):
        if selected[field] not in detail_text:
            raise AssertionError(f"native inspector dropped source field {field}")
    if shell.event_detail.dlineinfo("end-2c") is None:
        raise AssertionError("native inspector's final source character is not visible at the capture size")
    layout_observation = {
        "tree_columns": column_measurements,
        "selected_detail_source_fully_visible": True,
        "scope": "Tk font measurements and Text dlineinfo at the explicitly sized real window, not general responsive or assistive-technology evidence.",
    }

    def record(label, expected_event, expected_state, expected_focus):
        focus, widget = shell.focused_target()
        event_state = shell.session.events[expected_event]["state"]
        record_value = {
            "step": label,
            "event_id": expected_event,
            "event_state": event_state,
            "selected_event_id": shell.session.selected,
            "model_focus": shell.session.focus,
            "actual_focus": focus,
            "actual_widget": widget,
            "last_collision": shell.last_result["collision"] if shell.last_result else None,
        }
        if event_state != expected_state or focus != expected_focus or shell.session.focus != expected_focus:
            raise AssertionError(f"native interaction mismatch: {record_value}; expected {expected_state}/{expected_focus}")
        records.append(record_value)

    _key(shell, "event-tree", "<Alt-a>")
    record("Alt+A acknowledges selected open event", "air-feed", "acknowledged", "recheck")
    before = shell.session.state_digest()
    _key(shell, "recheck", "<Alt-a>")
    if before != shell.session.state_digest() or shell.last_result["collision"] != "already-acknowledged":
        raise AssertionError("native repeated acknowledgement changed state or hid its collision")
    record("repeated Alt+A is a no-op collision", "air-feed", "acknowledged", "recheck")
    _key(shell, "recheck", "<Alt-r>")
    record("Alt+R evaluates failing stored probe", "air-feed", "acknowledged", "recheck")
    _key(shell, "recheck", "<Alt-n>")
    record("Alt+N selects next open event without dragging", "return-sensor", "open", "event-tree")
    _key(shell, "event-tree", "<Alt-a>")
    record("Alt+A prepares second recovery", "return-sensor", "acknowledged", "recheck")
    _key(shell, "recheck", "<Alt-r>")
    record("Alt+R resolves passing stored probe", "return-sensor", "resolved", "next-open")
    # Direct keyboard invocation of a disabled action exposes the model collision.
    _key(shell, "next-open", "<Alt-a>")
    if shell.last_result["collision"] != "invalid-transition":
        raise AssertionError("resolved event did not report its native/model collision")
    record("Alt+A on resolved record is rejected", "return-sensor", "resolved", "next-open")
    _key(shell, "next-open", "<F6>")
    record("F6 advances to toggle hierarchy", "return-sensor", "resolved", "toggle-layout")
    _key(shell, "toggle-layout", "<Alt-g>")
    if shell.variant != "grouped-disclosure" or len(shell.node_to_event) != 5:
        raise AssertionError("native hierarchy toggle changed content or failed to build grouped widgets")
    record("Alt+G builds grouped disclosure with same events", "return-sensor", "resolved", "toggle-layout")
    _key(shell, "toggle-layout", "<F6>")
    record("F6 reaches readable announcement", "return-sensor", "resolved", "announce")

    capture_tool = shutil.which("import")
    capture_path = output_root / "native-smoke.png"
    if capture_tool:
        completed = subprocess.run(
            [capture_tool, "-window", hex(root.winfo_id()), str(capture_path)],
            capture_output=True, text=True, timeout=20, check=False,
        )
        if completed.returncode or not capture_path.is_file() or capture_path.stat().st_size == 0:
            capture = {"status": "unavailable", "reason": f"ImageMagick import failed with exit {completed.returncode}: {completed.stderr.strip()}"}
        else:
            capture = {
                "status": "captured", "tool": CAPTURE_TOOL_VERSION,
                "path": capture_path.name, "sha256": hashlib.sha256(capture_path.read_bytes()).hexdigest(),
                "pixel_size": _png_size(capture_path), "scope": "Only the original Tk application window, addressed by its native window ID.",
            }
    else:
        capture = {"status": "unavailable", "reason": "ImageMagick import executable not found; real widget interactions passed but no capture is claimed"}
    patchlevel = root.tk.call("info", "patchlevel")
    report = {
        "schema_version": 1,
        "check_id": "native-real-display-interaction",
        "state": "pass",
        "scope": "Real Tk widget construction and generated keyboard events, plus optional own-window PNG capture; not assistive-technology, device-control, universal visual-quality or independent-QA evidence.",
        "runtime": {"python": ".".join(map(str, sys.version_info[:3])), "tcl_tk_patchlevel": patchlevel, "windowing_system": root.tk.call("tk", "windowingsystem")},
        "initial_variant": variant,
        "final_variant": shell.variant,
        "steps": records,
        "grouped_event_ids": list(shell.node_to_event.values()),
        "layout_observation": layout_observation,
        "focus_order": shell.fixture["focus_order"],
        "capture": capture,
    }
    (output_root / "native-smoke.json").write_text(core.canonical_json(report), encoding="utf-8")
    root.update()
    return report


def probe_display():
    if not os.environ.get("DISPLAY"):
        print(json.dumps({"state": "unavailable", "reason": "DISPLAY is unset; this Tk X11 build cannot open a real window"}, sort_keys=True))
        return 3
    try:
        root = tk.Tk()
        patchlevel = root.tk.call("info", "patchlevel")
        root.destroy()
    except (tk.TclError, OSError) as exc:
        print(json.dumps({"state": "unavailable", "reason": f"{type(exc).__name__}: {exc}"}, sort_keys=True))
        return 3
    print(json.dumps({"state": "runtime-present-not-a-ui-pass", "tcl_tk_patchlevel": patchlevel}, sort_keys=True))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant", choices=core.VARIANTS, default="raw-flow")
    parser.add_argument("--probe", action="store_true", help="Probe display/Tk availability without claiming widget behavior")
    parser.add_argument("--smoke", action="store_true", help="Run real native widgets and generated keyboard events")
    parser.add_argument("--output-root", type=Path)
    args = parser.parse_args(argv)
    if args.probe:
        raise SystemExit(probe_display())
    if args.smoke and not args.output_root:
        parser.error("--smoke requires --output-root")
    try:
        root = tk.Tk()
    except (tk.TclError, OSError) as exc:
        parser.exit(3, f"native display unavailable: {type(exc).__name__}: {exc}\n")
    if args.smoke:
        try:
            report = run_smoke(root, args.variant, args.output_root)
            print(core.canonical_json(report), end="")
        finally:
            root.destroy()
        return
    shell = DiagnosticShell(root, variant=args.variant)
    root.mainloop()


if __name__ == "__main__":
    main()
