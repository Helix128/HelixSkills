#!/usr/bin/env python3
"""Original native Tk annotation editor backed by the shared command model."""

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

# Optional validator invocations are not required to pass -B. Importing an
# installed reference must still leave the package byte-for-byte unchanged.
sys.dont_write_bytecode = True

import core

HERE = Path(__file__).resolve().parent
FIXTURE_PATH = HERE / "fixture.json"
MAIN_FLOW = (
    "waveform-timeline", "marker-list", "persistent-inspector", "anchored-editor",
    "edit-annotation", "save-annotation", "undo", "redo", "pan", "zoom", "cycle-focus",
)


class AnnotationShell(tk.Frame):
    """Real native widgets; every edit/navigation command enters core.AnnotationSession."""

    def __init__(self, master, fixture_path=FIXTURE_PATH, variant="persistent-inspector"):
        super().__init__(master, background="#e9ede9", padx=12, pady=12)
        self.master = master
        self.fixture, self.fixture_bytes = core.read_fixture(fixture_path)
        self.session = core.AnnotationSession(self.fixture, variant)
        self.last_result = None
        self.syncing = False
        self.timeline_points = {}
        self.pack(fill="both", expand=True)
        master.title("Latch study / synthetic annotation take 07")
        master.geometry("1560x1100+0+0")
        master.minsize(1280, 960)
        self._style_widgets()
        self._build_widgets()
        self._bind_keyboard()
        self._apply_layout()
        self._populate_markers()
        self._refresh_all()

    def _style_widgets(self):
        style = ttk.Style(self)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure("TFrame", background="#e9ede9")
        style.configure("Panel.TLabelframe", background="#f7f8f5", borderwidth=1)
        style.configure("Panel.TLabelframe.Label", background="#e9ede9", foreground="#19332e", font=("TkDefaultFont", 11, "bold"))
        style.configure("TLabel", background="#e9ede9", foreground="#19332e")
        style.configure("Heading.TLabel", font=("TkDefaultFont", 18, "bold"))
        style.configure("Time.TLabel", font=("TkFixedFont", 12, "bold"), foreground="#913f25")
        style.configure("TButton", font=("TkDefaultFont", 10), padding=7)
        style.configure("Treeview", font=("TkDefaultFont", 10), rowheight=30, borderwidth=1)
        style.configure("Treeview.Heading", font=("TkDefaultFont", 10, "bold"))

    def _panel(self, name, text):
        return ttk.LabelFrame(self, name=name, text=text, style="Panel.TLabelframe", padding=8)

    def _build_widgets(self):
        header = ttk.Frame(self)
        header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        ttk.Label(header, text="LATCH STUDY / SYNTHETIC TAKE 07", style="Heading.TLabel").pack(side="left")
        self.current_time = ttk.Label(header, text="", style="Time.TLabel")
        self.current_time.pack(side="right")

        toolbar = ttk.Frame(self)
        toolbar.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        self.undo_button = ttk.Button(toolbar, text="Undo  Ctrl+Z", command=self.undo, takefocus=1)
        self.redo_button = ttk.Button(toolbar, text="Redo  Ctrl+Y", command=self.redo, takefocus=1)
        self.layout_button = ttk.Button(toolbar, text="Persistent ↔ anchored  Ctrl+L", command=self.toggle_layout, takefocus=1)
        for widget in (self.undo_button, self.redo_button, self.layout_button):
            widget.pack(side="right", padx=(8, 0))
        for text, command in (
            ("← marker  Alt+P", self.previous_marker), ("marker →  Alt+N", self.next_marker),
            ("Pan ←  Alt+Left", lambda: self.pan(-1500)), ("Pan →  Alt+Right", lambda: self.pan(1500)),
            ("Zoom out  Alt+Up", lambda: self.zoom("out")), ("Zoom in  Alt+Down", lambda: self.zoom("in")),
        ):
            ttk.Button(toolbar, text=text, command=command, takefocus=0).pack(side="left", padx=(0, 5))

        self.timeline_panel = self._panel("timeline-panel", "NAVIGABLE OVERVIEW / detail and full-take context")
        self.waveform_timeline = tk.Canvas(
            self.timeline_panel, name="waveform-timeline", height=360,
            background="#f7f8f5", highlightthickness=2, highlightbackground="#b5c1bb",
            highlightcolor="#a54829", takefocus=1,
        )
        self.waveform_timeline.pack(fill="both", expand=True, padx=2, pady=(2, 8))
        self.marker_list = ttk.Treeview(
            self.timeline_panel, name="marker-list", columns=("timecode", "state"), show="tree headings",
            selectmode="browse", height=6, takefocus=1,
        )
        self.marker_list.heading("#0", text="MARKER / CURRENT EDITED LABEL")
        self.marker_list.heading("timecode", text="EXACT TIMESTAMP")
        self.marker_list.heading("state", text="SAVE STATE")
        self.marker_list.column("#0", width=400, minwidth=240, stretch=True)
        self.marker_list.column("timecode", width=170, minwidth=150, stretch=False)
        self.marker_list.column("state", width=170, minwidth=155, stretch=False)
        self.marker_list.pack(fill="x", padx=2, pady=(0, 2))
        self.marker_list.bind("<<TreeviewSelect>>", self._on_marker_select)
        self.waveform_timeline.bind("<Configure>", lambda _event: self._draw_timeline())
        self.waveform_timeline.bind("<Button-1>", self._on_timeline_click)

        self.persistent_inspector = self._panel("inspector-panel", "PERSISTENT CONTEXT / same selected event")
        self.selected_context = tk.Text(
            self.persistent_inspector, name="selected-context", width=48, height=12, wrap="word",
            font=("TkFixedFont", 11), background="#f7f8f5", foreground="#19332e",
            relief="flat", padx=8, pady=8, takefocus=0,
        )
        self.selected_context.pack(fill="both", expand=True)
        self.inspector_note = ttk.Label(
            self.persistent_inspector,
            text="Saved source is read-only here. Draft copy is explicit below; selecting another marker never commits it.",
            wraplength=440, justify="left",
        )
        self.inspector_note.pack(fill="x", pady=(8, 0))

        self.editor_panel = self._panel("editor-panel", "ANNOTATION EDITOR / one shared command stack")
        ttk.Label(self.editor_panel, text="Edited label").pack(anchor="w")
        self.label_entry = ttk.Entry(self.editor_panel, name="annotation-label", width=48, font=("TkDefaultFont", 12), takefocus=1)
        self.label_entry.pack(fill="x", pady=(3, 8))
        ttk.Label(self.editor_panel, text="Annotation note / unsaved until Ctrl+S").pack(anchor="w")
        self.annotation_editor = tk.Text(
            self.editor_panel, name="annotation-editor", width=48, height=7, wrap="word",
            font=("TkDefaultFont", 12), background="#ffffff", foreground="#172621",
            insertbackground="#172621", selectbackground="#e7b19a",
            highlightthickness=2, highlightbackground="#91a59d", highlightcolor="#a54829",
            relief="solid", borderwidth=1, padx=8, pady=8, undo=False, takefocus=1,
        )
        self.annotation_editor.pack(fill="both", expand=True, pady=(3, 8))
        self.save_button = ttk.Button(self.editor_panel, name="save-annotation", text="Save selected annotation  Ctrl+S / Ctrl+Return", command=self.save_annotation, takefocus=1)
        self.save_button.pack(fill="x")
        self.draft_status = ttk.Label(self.editor_panel, text="", style="Time.TLabel", wraplength=460)
        self.draft_status.pack(fill="x", pady=(8, 0))

        self.announce = tk.Text(
            self, name="announce", height=2, wrap="word", font=("TkDefaultFont", 11),
            background="#f7f8f5", foreground="#19332e", relief="flat", padx=6, pady=6, takefocus=0,
        )
        self.announce.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        self.keyboard_hints = tk.Text(
            self, name="keyboard-hints", height=3, wrap="word", font=("TkFixedFont", 10),
            background="#e9ede9", foreground="#19332e", relief="flat", padx=2, pady=4, takefocus=0,
        )
        self.keyboard_hints.grid(row=4, column=0, columnspan=2, sticky="ew")
        self.columnconfigure(0, weight=3)
        self.columnconfigure(1, weight=2)
        self.rowconfigure(2, weight=1)
        self._set_readonly(self.keyboard_hints, (
            "KEYBOARD / no drag required — PageUp/PageDown or Alt+P/Alt+N: previous/next marker; Home/End on overview: first/last.\n"
            "Alt+Left/Right: pan; Alt+Up/Down: zoom out/in; F6: next real focus target; Tab: independent native focus.\n"
            "Type in label/note to draft; Ctrl+S or Ctrl+Return: explicit save; Ctrl+Z: undo; Ctrl+Y or Ctrl+Shift+Z: redo; Ctrl+L: persistent/anchored."
        ))

    def _bind_keyboard(self):
        for sequence, action in (
            ("<Alt-p>", self.previous_marker), ("<Alt-P>", self.previous_marker),
            ("<Alt-n>", self.next_marker), ("<Alt-N>", self.next_marker),
            ("<Alt-Left>", lambda: self.pan(-1500)), ("<Alt-Right>", lambda: self.pan(1500)),
            ("<Alt-Up>", lambda: self.zoom("out")), ("<Alt-Down>", lambda: self.zoom("in")),
            ("<Control-s>", self.save_annotation), ("<Control-S>", self.save_annotation),
            ("<Control-z>", self.undo), ("<Control-Z>", self.undo),
            ("<Control-y>", self.redo), ("<Control-Y>", self.redo),
            ("<Control-Shift-Z>", self.redo), ("<Control-l>", self.toggle_layout), ("<Control-L>", self.toggle_layout),
            ("<F6>", self.cycle_focus),
        ):
            self.master.bind_all(sequence, lambda _event, callback=action: self._keyboard(callback))
        for widget in (self.annotation_editor, self.label_entry, self.waveform_timeline, self.marker_list):
            for sequence, action in (("<Control-z>", self.undo), ("<Control-y>", self.redo), ("<Control-s>", self.save_annotation), ("<F6>", self.cycle_focus)):
                widget.bind(sequence, lambda _event, callback=action: self._keyboard(callback))
        self.annotation_editor.bind("<Control-Return>", lambda _event: self._keyboard(self.save_annotation))
        self.label_entry.bind("<Control-Return>", lambda _event: self._keyboard(self.save_annotation))
        self.annotation_editor.bind("<Control-a>", self._select_editor_all)
        self.annotation_editor.bind("<KeyRelease>", self._on_edit_key)
        self.label_entry.bind("<KeyRelease>", self._on_edit_key)
        for widget, callback in ((self.undo_button, self.undo), (self.redo_button, self.redo), (self.layout_button, self.toggle_layout), (self.save_button, self.save_annotation)):
            widget.bind("<Return>", lambda _event, action=callback: self._keyboard(action))
        for target, widget in self._focus_widgets().items():
            if isinstance(widget, (tuple, list)):
                targets = widget
            else:
                targets = (widget,)
            for current in targets:
                current.bind("<FocusIn>", lambda _event, name=target: self._on_focus_in(name), add="+")
        for widget in (self.waveform_timeline, self.marker_list):
            widget.bind("<Home>", lambda _event: self._keyboard(lambda: self.select_marker(self.session.order[0])))
            widget.bind("<End>", lambda _event: self._keyboard(lambda: self.select_marker(self.session.order[-1])))
            widget.bind("<Prior>", lambda _event: self._keyboard(self.previous_marker))
            widget.bind("<Next>", lambda _event: self._keyboard(self.next_marker))

    def _keyboard(self, action):
        action()
        return "break"

    def _select_editor_all(self, _event=None):
        self.annotation_editor.tag_remove("sel", "1.0", "end")
        self.annotation_editor.tag_add("sel", "1.0", "end-1c")
        self.annotation_editor.mark_set("insert", "1.0")
        self.annotation_editor.see("insert")
        return "break"

    def _set_readonly(self, widget, value):
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", value)
        widget.configure(state="disabled")

    def _apply_layout(self):
        for panel in (self.timeline_panel, self.persistent_inspector, self.editor_panel):
            panel.grid_forget()
        persistent = self.session.layout == "persistent-inspector"
        self.waveform_timeline.configure(height=360 if persistent else 260)
        self.selected_context.configure(height=12 if persistent else 9)
        self.annotation_editor.configure(height=7 if persistent else 3)
        self.inspector_note.configure(wraplength=440 if persistent else 680)
        if persistent:
            self.timeline_panel.grid(row=2, column=0, rowspan=2, sticky="nsew", padx=(0, 10))
            self.persistent_inspector.grid(row=2, column=1, sticky="nsew")
            self.editor_panel.grid(row=3, column=1, sticky="nsew", pady=(10, 0))
            self.columnconfigure(0, weight=3)
            self.columnconfigure(1, weight=2)
        else:
            self.timeline_panel.grid(row=2, column=0, columnspan=2, sticky="nsew", pady=(0, 10))
            self.persistent_inspector.grid(row=3, column=0, sticky="nsew", padx=(0, 10))
            self.editor_panel.grid(row=3, column=1, sticky="nsew")
            self.columnconfigure(0, weight=1)
            self.columnconfigure(1, weight=1)
        self.rowconfigure(2, weight=3)
        self.rowconfigure(3, weight=2)
        self.announce.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        self.keyboard_hints.grid(row=5, column=0, columnspan=2, sticky="ew")
        self.timeline_panel.configure(text=f"NAVIGABLE OVERVIEW / {self.session.layout} / no drag required")

    def _populate_markers(self):
        self.syncing = True
        self.marker_list.delete(*self.marker_list.get_children())
        for marker in self.fixture["markers"]:
            self.marker_list.insert("", "end", iid=marker["id"], text=marker["label"], values=(core.format_time(marker["timestamp_ms"]), "saved"))
        self.syncing = False

    def _refresh_all(self):
        self.syncing = True
        state = self.session.snapshot()
        self._apply_layout()
        selected = self.session.selected
        draft = self.session.drafts[selected]
        saved = self.session.saved[selected]
        self.current_time.configure(text=f"{selected} / {state['selected_timecode']} / {state['selected_timestamp_ms']} ms")
        if self.label_entry.get() != draft["label"]:
            self.label_entry.delete(0, "end")
            self.label_entry.insert(0, draft["label"])
        editor_value = self.annotation_editor.get("1.0", "end-1c")
        if editor_value != draft["note"]:
            self.annotation_editor.delete("1.0", "end")
            self.annotation_editor.insert("1.0", draft["note"])
        view = state["viewport"]
        self._set_readonly(self.selected_context, (
            f"SELECTED {selected}\nTIMESTAMP {state['selected_timecode']} = {state['selected_timestamp_ms']} ms (immutable)\n"
            f"VIEWPORT {view['start_ms']}–{view['end_ms']} ms / span {view['span_ms']} ms\nLAYOUT {state['layout']}\n"
            f"SAVED LABEL {saved['label']}\nSAVED NOTE {saved['note']}\n"
            f"DRAFT STATE {'DIRTY / unsaved and separate' if selected in state['dirty_marker_ids'] else 'saved'}"
        ))
        dirty = state["dirty_marker_ids"]
        self.draft_status.configure(text=(
            f"DRAFT {selected} / {state['selected_timecode']} / saved copy separate / {len(dirty)} dirty"
        ))
        for marker_id in self.session.order:
            self.marker_list.item(marker_id, text=self.session.drafts[marker_id]["label"], values=(core.format_time(self.session.timestamps[marker_id]), "DRAFT" if marker_id in dirty else "saved"))
        if self.marker_list.selection() != (selected,):
            self.marker_list.selection_set(selected)
        self.marker_list.focus(selected)
        self.marker_list.see(selected)
        self.undo_button.state(["!disabled"] if self.session.undo_stack else ["disabled"])
        self.redo_button.state(["!disabled"] if self.session.redo_stack else ["disabled"])
        self.save_button.state(["!disabled"] if dirty else ["disabled"])
        self._set_readonly(self.announce, f"{self.session.announcement}\nUNDO {len(self.session.undo_stack)} / REDO {len(self.session.redo_stack)} / model focus {self.session.focus}")
        self._draw_timeline()
        self.syncing = False

    def _draw_timeline(self):
        if not hasattr(self, "waveform_timeline"):
            return
        canvas = self.waveform_timeline
        canvas.delete("all")
        width, height = max(680, canvas.winfo_width()), max(300, canvas.winfo_height())
        duration = self.fixture["recording"]["duration_ms"]
        left, right, top, bottom = 28, width - 28, 42, height - 50
        plot_h = max(120, bottom - top)
        center_y = top + plot_h / 2
        canvas.create_text(left, 18, anchor="w", text="FULL TAKE 00:00.000–00:32.000 / synthetic arbitrary amplitude; viewport rectangle keeps overview context", fill="#19332e", font=("TkFixedFont", 11))
        canvas.create_line(left, center_y, right, center_y, fill="#a9b8b0", width=2)
        samples = self.fixture["recording"]["samples"]
        points = []
        for index, value in enumerate(samples):
            x = left + (right - left) * index / (len(samples) - 1)
            y = center_y - value * plot_h * 0.42 / 100
            points.extend((x, y))
        canvas.create_line(*points, fill="#315e57", width=2, smooth=False, tags=("synthetic-waveform",))
        viewport = self.session.snapshot()["viewport"]
        vx = left + (right - left) * viewport["start_ms"] / duration
        vw = (right - left) * viewport["span_ms"] / duration
        canvas.create_rectangle(vx, top - 9, vx + vw, bottom + 9, outline="#bb5b36", width=4, tags=("active-viewport",))
        self.timeline_points = {}
        for marker in self.fixture["markers"]:
            marker_id, timestamp = marker["id"], marker["timestamp_ms"]
            x = left + (right - left) * timestamp / duration
            self.timeline_points[marker_id] = x
            selected = marker_id == self.session.selected
            tags = ("marker", f"marker-{marker_id}", "selected-marker" if selected else "other-marker")
            canvas.create_line(x, top - 14, x, bottom + 20, fill="#a54829" if selected else "#64766f", width=5 if selected else 2, tags=tags)
            canvas.create_oval(x - (7 if selected else 4), top - 21, x + (7 if selected else 4), top - 7, fill="#a54829" if selected else "#64766f", outline="", tags=tags)
        canvas.create_text(left, height - 22, anchor="w", text=f"SELECTED {self.session.selected} at {core.format_time(self.session.selected_timestamp())}; Alt+arrows pan/zoom, PageUp/PageDown change markers", fill="#19332e", font=("TkDefaultFont", 11))

    def _on_timeline_click(self, event):
        marker_id = min(self.timeline_points, key=lambda candidate: abs(self.timeline_points[candidate] - event.x))
        if abs(self.timeline_points[marker_id] - event.x) <= 14:
            self.select_marker(marker_id)
        else:
            self.waveform_timeline.focus_set()

    def _on_marker_select(self, _event=None):
        if self.syncing:
            return
        selected = self.marker_list.selection()
        if selected and selected[0] != self.session.selected:
            self.select_marker(selected[0])

    def _on_edit_key(self, _event=None):
        if not self.syncing:
            self._sync_editor()

    def _sync_editor(self):
        if self.syncing:
            return None
        current = self.session.drafts[self.session.selected]
        label = self.label_entry.get()
        note = self.annotation_editor.get("1.0", "end-1c")
        if current == {"label": label, "note": note}:
            return None
        self.last_result = self.session.apply({"op": "edit", "label": label, "note": note})
        self._refresh_all()
        return self.last_result

    def _perform(self, action, restore_focus=True):
        self._sync_editor()
        self.last_result = result = self.session.apply(action)
        self._refresh_all()
        if restore_focus:
            self._set_focus(result["after"]["focus"])
        return result

    def select_marker(self, marker_id, move_focus=True):
        return self._perform({"op": "select", "marker_id": marker_id}, restore_focus=move_focus)

    def previous_marker(self):
        index = self.session.order.index(self.session.selected)
        return self.select_marker(self.session.order[(index - 1) % len(self.session.order)])

    def next_marker(self):
        index = self.session.order.index(self.session.selected)
        return self.select_marker(self.session.order[(index + 1) % len(self.session.order)])

    def pan(self, delta_ms):
        return self._perform({"op": "pan", "delta_ms": delta_ms})

    def zoom(self, direction):
        return self._perform({"op": "zoom", "direction": direction})

    def save_annotation(self):
        return self._perform({"op": "commit"})

    def undo(self):
        return self._perform({"op": "undo"})

    def redo(self):
        return self._perform({"op": "redo"})

    def toggle_layout(self):
        target = "anchored-editor" if self.session.layout == "persistent-inspector" else "persistent-inspector"
        return self._perform({"op": "layout", "layout": target})

    def _focus_widgets(self):
        return {
            "timeline": (self.waveform_timeline, self.marker_list),
            "editor": (self.label_entry, self.annotation_editor),
            "save": self.save_button,
            "undo": self.undo_button,
            "redo": self.redo_button,
            "layout": self.layout_button,
        }

    def _set_focus(self, target):
        widget = self._focus_widgets()[target]
        if isinstance(widget, (tuple, list)):
            widget = self.annotation_editor if target == "editor" else self.waveform_timeline if target == "timeline" else widget[0]
        widget.focus_set()

    def focused_target(self):
        actual = self.master.focus_get()
        for target, widgets in self._focus_widgets().items():
            candidates = widgets if isinstance(widgets, (tuple, list)) else (widgets,)
            if any(str(actual) == str(widget) for widget in candidates):
                return target, str(actual)
        return None, str(actual)

    def _on_focus_in(self, target):
        if self.syncing or self.session.focus == target:
            return
        self.last_result = self.session.apply({"op": "focus", "target": target})
        self.syncing = True
        self._set_readonly(self.announce, f"{self.session.announcement}\nUNDO {len(self.session.undo_stack)} / REDO {len(self.session.redo_stack)} / actual-focus synchronized: {target}")
        self.syncing = False

    def cycle_focus(self):
        target, _widget = self.focused_target()
        current = target or self.session.focus
        order = list(core.FOCUS_ORDER)
        following = order[(order.index(current) + 1) % len(order)] if current in order else order[0]
        self.last_result = self.session.apply({"op": "focus", "target": following})
        self._refresh_all()
        self._set_focus(following)
        return self.last_result


def _focus_independent(shell, target):
    shell.master.focus_force()
    shell._set_focus(target)
    shell.master.update_idletasks()
    shell.master.update()


def _key(shell, target, sequence):
    _focus_independent(shell, target)
    widgets = shell._focus_widgets()[target]
    widget = shell.annotation_editor if target == "editor" else widgets[0] if isinstance(widgets, (tuple, list)) else widgets
    widget.event_generate(sequence)
    shell.master.update_idletasks()
    shell.master.update()


def _replace_note(shell, note):
    """Edit the real Text widget, then dispatch its actual KeyRelease binding."""
    _focus_independent(shell, "editor")
    shell.annotation_editor.event_generate("<Control-a>")
    shell.master.update()
    shell.annotation_editor.event_generate("<BackSpace>")
    shell.master.update()
    shell.annotation_editor.insert("1.0", note)
    shell.annotation_editor.event_generate("<KeyRelease>", keysym="space")
    shell.master.update_idletasks()
    shell.master.update()
    if shell.annotation_editor.get("1.0", "end-1c") != note or shell.session.drafts[shell.session.selected]["note"] != note:
        raise AssertionError("real editor and shared draft model disagree")


def _png_size(path):
    raw = Path(path).read_bytes()
    if raw[:8] != b"\x89PNG\r\n\x1a\n" or len(raw) < 24:
        raise AssertionError("native capture is not a nonempty PNG")
    return list(struct.unpack(">II", raw[16:24]))


def measure_native_layout(shell):
    shell.master.update_idletasks()
    shell.master.update()
    state = shell.session.snapshot()
    widgets = {
        "timeline": shell.waveform_timeline,
        "marker_list": shell.marker_list,
        "persistent_inspector": shell.selected_context,
        "annotation_editor": shell.annotation_editor,
        "keyboard_hints": shell.keyboard_hints,
        "announcement": shell.announce,
    }
    widgets.update({
        "label_entry": shell.label_entry,
        "save_button": shell.save_button,
        "draft_status": shell.draft_status,
        "inspector_note": shell.inspector_note,
    })
    panels = {
        "timeline": shell.timeline_panel, "marker_list": shell.timeline_panel,
        "persistent_inspector": shell.persistent_inspector, "inspector_note": shell.persistent_inspector,
        "label_entry": shell.editor_panel, "annotation_editor": shell.editor_panel,
        "save_button": shell.editor_panel, "draft_status": shell.editor_panel,
    }
    metrics = {}
    for name, widget in widgets.items():
        min_height = 12 if name in ("inspector_note", "draft_status") else 24
        if not widget.winfo_ismapped() or widget.winfo_width() < 100 or widget.winfo_height() < min_height:
            raise AssertionError(f"native {name} is unmapped, clipped or collapsed: mapped={widget.winfo_ismapped()} {widget.winfo_width()}x{widget.winfo_height()}; minimum height {min_height}")
        panel = panels.get(name)
        if panel is not None:
            if widget.winfo_rootx() < panel.winfo_rootx() or widget.winfo_rooty() < panel.winfo_rooty() or widget.winfo_rootx() + widget.winfo_width() > panel.winfo_rootx() + panel.winfo_width() + 2 or widget.winfo_rooty() + widget.winfo_height() > panel.winfo_rooty() + panel.winfo_height() + 2:
                raise AssertionError(f"native {name} extends beyond its visible {panel.winfo_name()} panel")
        metrics[name] = {"width_px": widget.winfo_width(), "height_px": widget.winfo_height(), "mapped": bool(widget.winfo_ismapped()), "panel_bounds_checked": panel is not None}
    visible_marker_rows = {}
    for marker_id in shell.session.order:
        bounds = shell.marker_list.bbox(marker_id, "#0")
        if not bounds or bounds[3] < 20 or bounds[1] < 0 or bounds[1] + bounds[3] > shell.marker_list.winfo_height():
            raise AssertionError(f"native marker row {marker_id} is clipped or outside the visible Treeview: {bounds}")
        visible_marker_rows[marker_id] = list(bounds)
    metrics["marker_list"]["all_six_rows_visible"] = True
    for name in ("annotation_editor", "persistent_inspector", "keyboard_hints", "announcement"):
        widget = widgets[name]
        if widget.dlineinfo("end-2c") is None:
            raise AssertionError(f"native {name} final character is clipped at the capture size")
        metrics[name]["last_character_visible"] = True
    font = tkfont.Font(root=shell.master, font=ttk.Style(shell).lookup("Treeview", "font"))
    columns = {}
    for column in ("#0", "timecode", "state"):
        values = [shell.marker_list.item(item, "text") if column == "#0" else shell.marker_list.set(item, column) for item in shell.session.order]
        measured = max(font.measure(value) for value in values)
        allotted = int(shell.marker_list.column(column, "width"))
        if measured + 18 > allotted:
            raise AssertionError(f"native tree column {column} clips current state: {measured}+18 > {allotted}")
        columns[column] = {"widest_source_px": measured, "allotted_px": allotted, "guard_px": 18}
    if not shell.waveform_timeline.find_withtag("selected-marker"):
        raise AssertionError("native selected marker is absent from the real Canvas")
    actual_focus, _widget = shell.focused_target()
    if actual_focus != state["focus"]:
        raise AssertionError(f"native actual focus {actual_focus} differs from model {state['focus']}")
    return {
        "layout": state["layout"], "selected_marker_id": state["selected_marker_id"], "timestamp_ms": state["selected_timestamp_ms"],
        "actual_focus": actual_focus, "widgets_px": metrics, "tree_columns": columns, "visible_marker_rows_px": visible_marker_rows,
        "scope": "Real Tk dimensions, mapped parent-panel bounds, all six Treeview row boxes, font measurements, Text final-character visibility and selected Canvas tags at this exact window/layout; not a universal resize or assistive-technology result.",
    }


def _capture_window(shell, path):
    tool = shutil.which("import")
    if not tool:
        raise AssertionError("ImageMagick import is required for this declared native capture run")
    shell.master.update_idletasks()
    shell.master.update()
    completed = subprocess.run([tool, "-window", hex(shell.master.winfo_id()), str(path)], capture_output=True, text=True, timeout=20, check=False)
    if completed.returncode or not path.is_file() or path.stat().st_size == 0:
        raise AssertionError(f"own-window capture failed: exit {completed.returncode}: {completed.stderr.strip()}")
    version = subprocess.run([tool, "-version"], capture_output=True, text=True, timeout=10, check=False).stdout.splitlines()[0]
    return {
        "status": "captured", "path": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "pixel_size": _png_size(path), "tool_version": version,
        "scope": "Only the original running Tk top-level window, addressed by its actual native X11 window ID; not a model SVG or third-party screen.",
    }


def run_smoke(root, variant, output_root):
    output_root.mkdir(parents=True, exist_ok=True)
    if variant != "persistent-inspector":
        raise AssertionError("the paired same-state capture starts persistent and switches to anchored through a real key binding")
    shell = AnnotationShell(root, variant=variant)
    root.update_idletasks()
    root.update()
    steps = []

    def record(name, marker_id, focus):
        actual, _widget = shell.focused_target()
        entry = {
            "step": name, "expected_marker_id": marker_id, "selected_marker_id": shell.session.selected,
            "timestamp_ms": shell.session.selected_timestamp(), "expected_focus": focus,
            "model_focus": shell.session.focus, "actual_focus": actual,
            "undo_depth": len(shell.session.undo_stack), "redo_depth": len(shell.session.redo_stack),
            "dirty_marker_ids": shell.session.dirty_ids(),
        }
        if shell.session.selected != marker_id or actual != focus or shell.session.focus != focus:
            raise AssertionError(f"native focus/context mismatch: {entry}")
        steps.append(entry)

    _key(shell, "timeline", "<Next>")
    record("PageDown selects latch", "m-latch", "timeline")
    _key(shell, "timeline", "<Alt-Right>")
    record("Alt+Right pans without changing latch timestamp", "m-latch", "timeline")
    if shell.session.selected_timestamp() != 6750 or shell.session.center != 7500:
        raise AssertionError("pan lost exact latch timestamp or viewport")
    _key(shell, "timeline", "<Alt-Down>")
    record("Alt+Down zooms without changing latch timestamp", "m-latch", "timeline")
    if shell.session.span != 6000 or shell.session.selected_timestamp() != 6750:
        raise AssertionError("zoom lost exact latch timestamp or span")
    _key(shell, "timeline", "<F6>")
    record("F6 reaches the actual annotation editor", "m-latch", "editor")
    latch_note = "Unsaved latch draft: compare both shoulders before saving."
    _replace_note(shell, latch_note)
    record("typing changes latch draft without saving", "m-latch", "editor")
    _key(shell, "editor", "<Alt-n>")
    record("Alt+N selects relay and retains latch draft", "m-relay", "timeline")
    _key(shell, "timeline", "<Alt-p>")
    record("Alt+P returns to latch", "m-latch", "timeline")
    if shell.annotation_editor.get("1.0", "end-1c") != latch_note:
        raise AssertionError("native marker round trip discarded unsaved Text content")
    _key(shell, "timeline", "<Alt-n>")
    record("second Alt+N selects relay again", "m-relay", "timeline")
    _key(shell, "timeline", "<F6>")
    relay_note = "Relay note saved during the repeated-detail pass."
    _replace_note(shell, relay_note)
    record("relay draft is edited in the same widget", "m-relay", "editor")
    _key(shell, "editor", "<Control-s>")
    record("Ctrl+S explicitly saves relay and moves focus to save", "m-relay", "save")
    original_relay = next(marker["note"] for marker in shell.fixture["markers"] if marker["id"] == "m-relay")
    if shell.session.saved["m-relay"]["note"] != relay_note:
        raise AssertionError("native explicit save did not update shared saved state")
    _key(shell, "save", "<Alt-p>")
    record("Alt+P selects latch while relay stays saved", "m-latch", "timeline")
    _key(shell, "timeline", "<Control-z>")
    record("undo selection restores relay and save focus", "m-relay", "save")
    _key(shell, "save", "<Control-z>")
    record("undo save restores original saved relay content", "m-relay", "editor")
    if shell.session.saved["m-relay"]["note"] != original_relay or shell.session.drafts["m-relay"]["note"] != relay_note:
        raise AssertionError("undo save did not restore prior saved content while retaining its pre-save draft")
    _key(shell, "editor", "<Control-z>")
    record("undo draft restores original relay editor content", "m-relay", "editor")
    if shell.session.drafts["m-relay"]["note"] != original_relay or shell.annotation_editor.get("1.0", "end-1c") != original_relay:
        raise AssertionError("undo did not restore both editor content and shared model content")
    _key(shell, "editor", "<Control-y>")
    record("redo reapplies relay draft", "m-relay", "editor")
    _key(shell, "editor", "<Control-y>")
    record("redo reapplies explicit relay save", "m-relay", "save")
    _key(shell, "save", "<Control-y>")
    record("redo selects latch and retains its separate draft", "m-latch", "timeline")
    _key(shell, "timeline", "<F6>")
    record("F6 returns to the retained latch draft", "m-latch", "editor")
    if shell.annotation_editor.get("1.0", "end-1c") != latch_note or shell.session.dirty_ids() != ["m-latch"]:
        raise AssertionError("redo/select path silently saved or lost the latch draft")

    persistent_semantic = shell.session.semantic_snapshot()
    persistent_commands = list(shell.session.undo_stack)
    persistent_metrics = measure_native_layout(shell)
    persistent_capture = _capture_window(shell, output_root / "native-persistent.png")
    persistent_state = shell.session.snapshot()
    record("persistent-inspector captured at the real current state", "m-latch", "editor")

    _key(shell, "editor", "<Control-l>")
    record("Ctrl+L moves the same editor to anchored arrangement", "m-latch", "editor")
    if shell.session.layout != "anchored-editor":
        raise AssertionError("Ctrl+L did not switch actual native arrangement")
    anchored_semantic = shell.session.semantic_snapshot()
    if persistent_semantic != anchored_semantic:
        raise AssertionError("persistent/anchored arrangements disagree on content, selection, timestamp, viewport or focus")
    if [entry["command"] for entry in shell.session.undo_stack[:-1]] != [entry["command"] for entry in persistent_commands]:
        raise AssertionError("layout switch fragmented the prior undo stack")
    anchored_metrics = measure_native_layout(shell)
    anchored_capture = _capture_window(shell, output_root / "native-anchored.png")
    anchored_state = shell.session.snapshot()
    record("anchored-editor captured at the same semantic state", "m-latch", "editor")

    report = {
        "schema_version": 1,
        "check_id": "native-real-tk-interaction-capture",
        "state": "pass",
        "scope": "Actual Tk widgets, real X11 window and generated native key events under Xvfb; no foreign widget objects and no GPU/accessibility/physical-device claim. Raster pixels require separate direct inspection.",
        "runtime": {
            "python": ".".join(map(str, sys.version_info[:3])),
            "tcl_tk_patchlevel": root.tk.call("info", "patchlevel"),
            "windowing_system": root.tk.call("tk", "windowingsystem"),
            "display_kind": "Xvfb virtual X11 display running actual Tk; not a hardware display or GPU observation",
        },
        "initial_variant": variant,
        "final_variant": shell.session.layout,
        "same_state_comparison": {
            "selected_marker_id": persistent_state["selected_marker_id"],
            "selected_timestamp_ms": persistent_state["selected_timestamp_ms"],
            "persistent_semantic_sha256": core.digest_json(persistent_semantic),
            "anchored_semantic_sha256": core.digest_json(anchored_semantic),
            "semantic_snapshot_equal": persistent_semantic == anchored_semantic,
            "focus_preserved_in_model_and_actual_widget": True,
            "layout_command_preserves_prior_history": True,
            "persistent_state": persistent_state,
            "anchored_state": anchored_state,
        },
        "steps": steps,
        "layout_observations": [persistent_metrics, anchored_metrics],
        "captures": [persistent_capture, anchored_capture],
        "visual_review_status": "pending separate direct image inspection; this runtime report does not self-certify visual quality",
        "limits": ["One 1560x1100 X11 host window and two arrangements", "No screen reader, VoiceOver, physical audio, real recording, device measurement or independent QA", "No alternate operating-system theme or complete resize matrix"],
    }
    (output_root / "native-smoke.json").write_text(core.canonical_json(report), encoding="utf-8")
    return report


def probe_tools():
    missing = [name for name in ("Xvfb-run", "import") if not shutil.which(name.lower() if name == "Xvfb-run" else name)]
    if missing:
        print(json.dumps({"state": "unavailable", "reason": f"missing native observation tools: {missing}"}, sort_keys=True))
        return 3
    try:
        interp = tk.Tcl()
        patchlevel = interp.eval("info patchlevel")
    except (tk.TclError, OSError) as exc:
        print(json.dumps({"state": "unavailable", "reason": f"{type(exc).__name__}: {exc}"}, sort_keys=True))
        return 3
    print(json.dumps({"state": "runtime-tools-present-not-a-ui-pass", "tcl_tk_patchlevel": patchlevel, "requires": "xvfb-run -a python3 demo/native.py --smoke --output-root ..."}, sort_keys=True))
    return 0


def main(argv=None, default_variant="persistent-inspector"):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant", choices=core.VARIANTS, default=default_variant)
    parser.add_argument("--probe-tools", action="store_true", help="Probe optional real-Tk/capture prerequisites without claiming behavior")
    parser.add_argument("--smoke", action="store_true", help="Run actual native widgets, keyboard events and two same-state captures")
    parser.add_argument("--output-root", type=Path)
    args = parser.parse_args(argv)
    if args.probe_tools:
        raise SystemExit(probe_tools())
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
    AnnotationShell(root, variant=args.variant)
    root.mainloop()


if __name__ == "__main__":
    main()
