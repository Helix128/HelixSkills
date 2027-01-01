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
        # Wait for actual window mapping before requesting input focus. A widget
        # focus_set here is not a real X11 focus transition in every display.

    def _style_widgets(self):
        # A named font is a Tk resource, not a literal font family. Keep the alias
        # intact for text measurement and rendering, without changing desktop
        # preferences or the global TkFixedFont definition.
        self.tree_font = tkfont.nametofont("TkFixedFont")
        self.default_font = tkfont.nametofont("TkDefaultFont")
        self.column_heading_font = tkfont.Font(root=self, font=self.tree_font.name)
        self.column_heading_font.configure(weight="bold")
        self.heading_font = tkfont.Font(root=self, font=self.tree_font.name)
        self.heading_font.configure(size=16, weight="bold")
        style = ttk.Style(self)
        # The built-in clam theme is a Tk adapter resource, not a borrowed asset.
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure("Treeview", font=self.tree_font.name, rowheight=26, borderwidth=1)
        style.configure("Treeview.Heading", font=self.column_heading_font, borderwidth=1)
        style.configure("TButton", font=self.default_font.name, padding=7)
        style.map("TButton", foreground=[("disabled", "#555555")])
        style.configure("TLabel", background="#f4f4f0", foreground="#161616")
        style.configure("Heading.TLabel", font=self.heading_font)
        style.configure("State.TLabel", font=self.tree_font.name)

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
        state_min = self.tree_font.measure("ACKNOWLEDGED") + max(10, self.tree_font.measure("  "))
        self.event_tree.column("state", width=max(170, state_min), minwidth=state_min, stretch=False)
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
            font=self.tree_font.name, background="white", foreground="#161616",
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
            font=self.tree_font.name, background="white", foreground="#161616",
            relief="solid", borderwidth=1, padx=8, pady=8,
        )
        self.announce.pack(fill="both", expand=True)
        ttk.Label(
            self,
            text="KEYS: Up/Down select · Home/End first/last · Left/Right disclose · Enter activates actions · F6 follows actual focus through tree, detail, actions and announcement · Tab moves independently · detail scrolls with keyboard · no drag path",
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
        self.event_tree.bind("<Home>", lambda event: self._keyboard(self._first_event))
        self.event_tree.bind("<End>", lambda event: self._keyboard(self._last_event))
        for target, action in (
            ("acknowledge", self.acknowledge), ("recheck", self.recheck),
            ("next-open", self.next_open), ("toggle-layout", self.toggle_layout),
        ):
            # Native Tk activates buttons with Space by default; Return needs an
            # explicit equivalent when the skill documents it as an action key.
            self._focus_widgets()[target].bind("<Return>", lambda event, callback=action: self._keyboard(callback))
        for target, widget in self._focus_widgets().items():
            widget.bind("<FocusIn>", lambda event, current=target: self._on_focus_in(current), add="+")

    def _keyboard(self, action):
        action()
        return "break"

    def _first_event(self):
        return self.select_event(self.fixture["events"][0]["id"])

    def _last_event(self):
        return self.select_event(self.fixture["events"][-1]["id"])

    def _on_focus_in(self, target):
        """Synchronize independent Tab/mouse/programmatic focus with the model."""
        if self.session.focus == target:
            return
        self.session.focus = target
        self.session.announcement = f"Focus is {target}. {core.FOCUS_HELP[target]}"
        self._set_readonly(self.announce, self.session.announcement)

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

    def _focus_widgets(self):
        return {
            "event-tree": self.event_tree,
            "event-detail": self.event_detail,
            "acknowledge": self.acknowledge_button,
            "recheck": self.recheck_button,
            "next-open": self.next_open_button,
            "toggle-layout": self.toggle_layout_button,
            "announce": self.announce,
        }

    def _set_focus(self, target):
        self._focus_widgets()[target].focus_set()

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
        current, _widget = self.focused_target()
        if current is not None:
            self._on_focus_in(current)
        else:
            current = self.session.focus
        target = order[(order.index(current) + 1) % len(order)] if current in order else order[0]
        result = self.session.apply({"op": "focus", "target": target})
        self.last_result = result
        self._refresh()
        self._set_focus(target)
        return result

    def focused_target(self):
        focused = self.master.focus_get()
        mapping = {str(widget): target for target, widget in self._focus_widgets().items()}
        return mapping.get(str(focused)), str(focused)


def prepare_native_window(shell):
    """Map the real window before input focus, with an event-driven deadline."""
    master = shell.master
    required = {
        "root": master,
        "event_tree": shell.event_tree,
        "acknowledge_button": shell.acknowledge_button,
    }
    readiness = tk.StringVar(master=master, value="waiting-for-map")

    def check_mapped(_event=None):
        if all(widget.winfo_ismapped() for widget in required.values()):
            readiness.set("mapped")

    master.bind("<Map>", check_mapped, add="+")
    for widget in (shell.event_tree, shell.acknowledge_button):
        widget.bind("<Map>", check_mapped, add="+")
    deadline = master.after(2000, readiness.set, "map-deadline")
    check_mapped()
    if readiness.get() != "mapped":
        # wait_variable runs the actual Tk event loop; after() is a deadline,
        # not a sleep or an assertion that an unmapped window is ready.
        master.wait_variable(readiness)
    if readiness.get() != "mapped":
        raise AssertionError("native map readiness deadline before focus/key events: root or required widgets remained unmapped")
    master.after_cancel(deadline)
    master.update_idletasks()
    master.update()
    master.focus_force()
    shell._set_focus(shell.session.focus)
    master.update_idletasks()
    master.update()
    actual, widget = shell.focused_target()
    if actual != shell.session.focus:
        raise AssertionError(f"native input focus not initialized after map: expected {shell.session.focus}, actual {actual}, widget {widget}")
    return {
        "root_mapped": True,
        "event_tree_mapped": True,
        "acknowledge_button_mapped": True,
        "event_loop": "Tk wait_variable driven by Map events plus a 2000ms after deadline; no sleep",
        "focus_before_first_generated_key": actual,
        "model_focus_before_first_generated_key": shell.session.focus,
    }


def _assert_runtime_active(shell):
    if getattr(shell.master, "_native_smoke_deadline", False):
        raise AssertionError("native smoke deadline exceeded; this is a failed real runtime check, not unavailable evidence")


def _focus_independent(shell, target):
    """Move native focus independently and verify it before any generated key."""
    _assert_runtime_active(shell)
    shell.master.focus_force()
    shell._focus_widgets()[target].focus_set()
    shell.master.update_idletasks()
    shell.master.update()
    _assert_runtime_active(shell)
    actual, widget = shell.focused_target()
    if actual != target or shell.session.focus != target:
        raise AssertionError(
            f"focus before generated key: target={target}, actual={actual}, "
            f"model={shell.session.focus}, widget={widget}; key was not generated"
        )
def _key(shell, target, sequence):
    """Generate a native key after proving focus; never substitute invoke()."""
    _focus_independent(shell, target)
    _assert_runtime_active(shell)
    before_focus, before_widget = shell.focused_target()
    before_model_focus = shell.session.focus
    before_selected_id = shell.session.selected
    before_state = shell.session.events[before_selected_id]["state"] if before_selected_id else None
    shell._focus_widgets()[target].event_generate(sequence)
    shell.master.update_idletasks()
    shell.master.update()
    _assert_runtime_active(shell)
    after_focus, after_widget = shell.focused_target()
    shell.key_events.append({
        "keysym": sequence[1:-1],
        "target": target,
        "before_actual_focus": before_focus,
        "before_model_focus": before_model_focus,
        "before_widget": before_widget,
        "before_selected_event_id": before_selected_id,
        "before_event_state": before_state,
        "after_actual_focus": after_focus,
        "after_model_focus": shell.session.focus,
        "after_widget": after_widget,
        "after_selected_event_id": shell.session.selected,
        "after_event_state": shell.session.events[shell.session.selected]["state"] if shell.session.selected else None,
        "actual_event_generate": True,
        "invoke_fallback_used": False,
    })


def measure_layout(shell):
    """Derive fit from actual text and the resolved named font, never a pixel target."""
    _assert_runtime_active(shell)
    declaration = ttk.Style(shell).lookup("Treeview", "font")
    tree_font = tkfont.nametofont(declaration)
    source_actual = shell.tree_font.actual()
    resolved_actual = tree_font.actual()
    for key in ("family", "size", "weight", "slant"):
        if resolved_actual[key] != source_actual[key]:
            raise AssertionError(f"tree font does not preserve logical named font {key}: source={source_actual}, resolved={resolved_actual}")
    if declaration == resolved_actual["family"]:
        raise AssertionError(f"TkFixedFont was treated as a literal family instead of the resolved named font: {resolved_actual}")
    font_record = {
        "logical_named_font": shell.tree_font.name,
        "style_declaration": declaration,
        "actual_family": resolved_actual["family"],
        "actual_size": resolved_actual["size"],
        "source_actual": source_actual,
        "resolved_actual": resolved_actual,
        "source_is_tk_named_resource": True,
        "preferences_overwritten": False,
    }
    column_measurements = {}
    margin = max(10, tree_font.measure("  "))
    actual_states = {event["state"].upper() for event in shell.session.events.values()}
    if actual_states != {"OPEN", "ACKNOWLEDGED", "RESOLVED"}:
        raise AssertionError(f"layout must inspect every dynamic state, not an initial subset: {actual_states}")
    state_text_widths = {state.upper(): tree_font.measure(state.upper()) for state in core.STATES}
    if state_text_widths["ACKNOWLEDGED"] != max(state_text_widths.values()):
        raise AssertionError(f"ACKNOWLEDGED is not the measured maximum dynamic state: {state_text_widths}")
    for column in ("#0", "state", "reading", "expected"):
        values = [
            shell.event_tree.set(item, column) if column != "#0" else shell.event_tree.item(item, "text")
            for item in shell.node_to_event
        ]
        measured = max(tree_font.measure(value) for value in values)
        allotted = int(shell.event_tree.column(column, "width"))
        if measured + margin > allotted:
            raise AssertionError(
                f"native {column} cells cannot contain source text after transitions: "
                f"measured {measured}, padding {margin}, allotted {allotted}; "
                f"font={resolved_actual['family']} {resolved_actual['size']}"
            )
        column_measurements[column] = {
            "widest_source_px": measured, "column_px": allotted,
            "padding_guard_px": margin, "required_with_margin_px": measured + margin,
        }
    selected = shell.session.events[shell.session.selected]
    detail_text = shell.event_detail.get("1.0", "end-1c")
    for field in ("title", "reading", "expected", "detail", "next_action"):
        if selected[field] not in detail_text:
            raise AssertionError(f"native inspector dropped source field {field}")
    if shell.event_detail.dlineinfo("end-2c") is None:
        raise AssertionError("native inspector's final source character is not visible at the capture size")
    return {
        "measurement_point": "after all scripted state transitions and independent keyboard/focus routes, before capture",
        "actual_states": sorted(actual_states),
        "state_text_widths_px": state_text_widths,
        "maximum_state_text": "ACKNOWLEDGED",
        "font": font_record,
        "margin_basis": "max(10 px, actual font measurement of two spaces); no universal state-width constant",
        "tree_columns": column_measurements,
        "selected_detail_source_fully_visible": True,
        "scope": "Actual root Tk logical-font resolution, text measurements after all states, and Text dlineinfo at this mapped window. This is one runtime profile, not a general font size, DPI or accessibility claim.",
    }


def _png_size(path):
    data = Path(path).read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n" or len(data) < 24:
        raise AssertionError("native capture is not a nonempty PNG")
    return list(struct.unpack(">II", data[16:24]))


def run_smoke(root, variant, output_root):
    output_root.mkdir(parents=True, exist_ok=True)
    shell = DiagnosticShell(root, variant=variant)
    shell.key_events = []
    readiness = prepare_native_window(shell)
    records = []
    expected_variant = "grouped-disclosure" if variant == "raw-flow" else "raw-flow"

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

    _key(shell, "acknowledge", "<Return>")
    record("Return activates the independently focused Acknowledge button", "air-feed", "acknowledged", "recheck")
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
    if shell.variant != expected_variant or len(shell.node_to_event) != 5:
        raise AssertionError(f"native hierarchy toggle did not reach {expected_variant} from {variant} while retaining five events")
    record(f"Alt+G switches initial {variant} to {expected_variant}", "return-sensor", "resolved", "toggle-layout")
    _key(shell, "toggle-layout", "<F6>")
    record("F6 reaches readable announcement from the new hierarchy", "return-sensor", "resolved", "announce")

    # FocusIn must override the stale model target created by earlier actions.
    _focus_independent(shell, "next-open")
    _key(shell, "next-open", "<F6>")
    record("F6 after independent next-open focus reaches toggle-layout, not a stale target", "return-sensor", "resolved", "toggle-layout")

    # X11 Treeview Home/End require explicit selection bindings; test actual keys.
    _focus_independent(shell, "event-tree")
    _key(shell, "event-tree", "<Home>")
    record("Home selects the first event after independent focus", "air-feed", "acknowledged", "event-tree")
    _key(shell, "event-tree", "<End>")
    record("End selects the last event after independent focus", "self-test", "resolved", "event-tree")
    _key(shell, "event-tree", "<Home>")
    record("Home restores the first event", "air-feed", "acknowledged", "event-tree")
    shell.select_event("return-sensor")
    root.update_idletasks()
    root.update()
    _key(shell, "event-tree", "<Tab>")
    record("Tab moves independently from event-tree to event-detail and FocusIn synchronizes", "return-sensor", "resolved", "event-detail")
    _key(shell, "event-detail", "<F6>")
    record("F6 follows independent detail focus to acknowledge", "return-sensor", "resolved", "acknowledge")

    # Leave session.focus deliberately one step behind actual widget focus through
    # Tab. FocusIn plus cycle_focus's focus_get must reach the documented neighbor.
    _focus_independent(shell, "next-open")
    _key(shell, "next-open", "<F6>")
    record("F6 follows the actual next-open widget to toggle-layout", "return-sensor", "resolved", "toggle-layout")
    _key(shell, "next-open", "<Tab>")
    record("Tab moves next-open to toggle-layout without stale model focus", "return-sensor", "resolved", "toggle-layout")
    _key(shell, "toggle-layout", "<F6>")
    record("F6 reaches announce after independent Tab navigation", "return-sensor", "resolved", "announce")

    layout_observation = measure_layout(shell)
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
        "check_id": "native-grouped-real-display-interaction" if variant == "grouped-disclosure" else "native-real-display-interaction",
        "state": "pass",
        "scope": "Real Tk widget construction and generated keyboard events, plus optional own-window PNG capture; not assistive-technology, device-control, universal visual-quality or independent-QA evidence.",
        "runtime": {"python": ".".join(map(str, sys.version_info[:3])), "tcl_tk_patchlevel": patchlevel, "windowing_system": root.tk.call("tk", "windowingsystem"), "DISPLAY": os.environ.get("DISPLAY"), "xvfb": bool(shutil.which("xvfb-run"))},
        "readiness": readiness,
        "key_events": shell.key_events,
        "initial_variant": variant,
        "final_variant": shell.variant,
        "steps": records,
        "final_event_ids": list(shell.node_to_event.values()),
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
        def deadline():
            root._native_smoke_deadline = True
        timer = root.after(40000, deadline)
        try:
            report = run_smoke(root, args.variant, args.output_root)
            print(core.canonical_json(report), end="")
        finally:
            try:
                root.after_cancel(timer)
            except tk.TclError:
                pass
            finally:
                root.destroy()
        return
    shell = DiagnosticShell(root, variant=args.variant)
    prepare_native_window(shell)
    root.mainloop()


if __name__ == "__main__":
    main()
