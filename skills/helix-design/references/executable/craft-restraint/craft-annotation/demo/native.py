#!/usr/bin/env python3
"""Original native Tk annotation editor backed by the shared command model."""

from __future__ import annotations

import argparse
import copy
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
        self._restoring_native_context = False
        self._pending_edit_context = None
        self._last_refreshed_marker = self.session.selected
        self._marker_ui_contexts = {}
        self._last_editable_by_marker = {}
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
        self.annotation_editor.bind("<KeyPress>", self._remember_edit_context, add="+")
        self.annotation_editor.bind("<KeyRelease>", self._on_edit_key)
        self.label_entry.bind("<KeyPress>", self._remember_edit_context, add="+")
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
        # Content is already current. Only after a marker change do we restore
        # that marker's own cached insertion/selection state, never another
        # marker's screen leftovers. Undo/redo applies its frame explicitly later.
        if selected != self._last_refreshed_marker:
            self._restore_cached_annotation_state(selected)
            self._last_refreshed_marker = selected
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
        if self.syncing or self._restoring_native_context:
            return
        selected = self.marker_list.selection()
        if selected and selected[0] != self.session.selected:
            self.select_marker(selected[0])

    def _on_edit_key(self, _event=None):
        if not self.syncing and not self._restoring_native_context:
            self._sync_editor()

    def _context_widgets(self):
        """Stable semantic widget IDs, independent of Tk path/regrid identity."""
        return {
            "annotation-label": self.label_entry,
            "annotation-editor": self.annotation_editor,
            "waveform-timeline": self.waveform_timeline,
            "marker-list": self.marker_list,
            "save-annotation": self.save_button,
            "undo": self.undo_button,
            "redo": self.redo_button,
            "layout": self.layout_button,
        }

    def focused_widget_id(self):
        actual = self.master.focus_get()
        for widget_id, widget in self._context_widgets().items():
            if actual == widget:
                return widget_id
        return None

    def _annotation_values(self):
        entry_selection = []
        if self.label_entry.selection_present():
            try:
                entry_selection = [int(self.label_entry.index("sel.first")), int(self.label_entry.index("sel.last"))]
            except tk.TclError:
                entry_selection = []
        return {
            "entry": {
                "insert": int(self.label_entry.index("insert")),
                "selection": entry_selection,
                "xview": [float(value) for value in self.label_entry.xview()],
            },
            "text": {
                "insert": str(self.annotation_editor.index("insert")),
                "selection": [str(self.annotation_editor.index(value)) for value in self.annotation_editor.tag_ranges("sel")],
            },
        }

    def _capture_native_context(self):
        """Read actual Tk state for a model frame, never a widget pointer."""
        values = self._annotation_values()
        selected = self.session.selected
        self._marker_ui_contexts[selected] = copy.deepcopy(values)
        focused = self.focused_widget_id()
        if focused in ("annotation-label", "annotation-editor"):
            self._last_editable_by_marker[selected] = focused
        return {
            "schema_version": 1,
            "marker_id": selected,
            "focused_widget_id": focused,
            **values,
        }

    def _cached_annotation_values(self, marker_id):
        values = self._marker_ui_contexts.get(marker_id)
        if values is not None:
            return copy.deepcopy(values)
        # First visit to a marker: use its own content, with no borrowed
        # selection/caret from whichever marker was previously on screen.
        return {
            "entry": {"insert": len(self.session.drafts[marker_id]["label"]), "selection": [], "xview": [0.0, 1.0]},
            "text": {"insert": self.annotation_editor.index("end-1c"), "selection": []},
        }

    def _apply_annotation_values(self, values):
        """Restore after content/layout work; also clear absent selections."""
        entry_values, text_values = values["entry"], values["text"]
        self.label_entry.selection_clear()
        self.annotation_editor.tag_remove("sel", "1.0", "end")
        length = len(self.label_entry.get())
        insert = max(0, min(length, int(entry_values.get("insert", 0))))
        self.label_entry.icursor(insert)
        selection = entry_values.get("selection", [])
        if selection:
            first, last = max(0, min(length, int(selection[0]))), max(0, min(length, int(selection[1])))
            if first != last:
                self.label_entry.selection_range(first, last)
                self.label_entry.icursor(insert)
        xview = entry_values.get("xview") or [0.0]
        self.label_entry.xview_moveto(xview[0])
        # Let Configure settle the actual widget width inside the existing
        # restore guard before computing the visible window. The root layout
        # has just been regridded above; scroll moved now, history unchanged.
        self.master.update_idletasks()
        # Preserve contextual scrolling without forcing the logical caret.
        # Only an actual text-end caret explicitly moves the viewport to its
        # tail; middle carets expose their current index, not a forced End.
        if self.label_entry.index("insert") == len(self.label_entry.get()):
            self.label_entry.xview_moveto(1.0)
        else:
            self.label_entry.xview(self.label_entry.index("insert"))
        self.annotation_editor.mark_set("insert", text_values.get("insert", "1.0"))
        selection = text_values.get("selection", [])
        for index in range(0, len(selection) - 1, 2):
            self.annotation_editor.tag_add("sel", selection[index], selection[index + 1])
        self.annotation_editor.see("insert")
        self._marker_ui_contexts[self.session.selected] = copy.deepcopy({"entry": entry_values, "text": text_values})

    def _restore_cached_annotation_state(self, marker_id):
        self._apply_annotation_values(self._cached_annotation_values(marker_id))

    def _restore_native_context(self, context):
        """Restore actual widget identity/INSERT/SEL after frame restoration."""
        if context is None:
            raise core.AnnotationError("undo/redo native frame has no actual edit context")
        if context.get("marker_id") != self.session.selected:
            raise core.AnnotationError("native restoration marker differs from restored command marker")
        previous_syncing = self.syncing
        self.syncing = True
        self._restoring_native_context = True
        try:
            self._apply_annotation_values({"entry": context["entry"], "text": context["text"]})
            widget_id = context.get("focused_widget_id")
            if widget_id:
                self._context_widgets()[widget_id].focus_set()
            # A real button or other field remains itself; never force Text on
            # an Entry frame or vice versa simply because legacy focus='editor'.
        finally:
            self.syncing = previous_syncing
            self._restoring_native_context = False

    def _remember_edit_context(self, _event=None):
        """Capture BEFORE Tk class bindings mutate content or selection."""
        if not self.syncing and not self._restoring_native_context:
            self._pending_edit_context = self._capture_native_context()

    def _sync_editor(self):
        if self.syncing or self._restoring_native_context:
            return None
        before = self._pending_edit_context or self._capture_native_context()
        self._pending_edit_context = None
        current = self.session.drafts[self.session.selected]
        label = self.label_entry.get()
        note = self.annotation_editor.get("1.0", "end-1c")
        self.session.set_native_edit_context(before)
        if current == {"label": label, "note": note}:
            # Arrow/Home/End/caret-only changes update native context without
            # creating a command or clearing redo.
            self.session.set_native_edit_context(self._capture_native_context())
            return None
        self.last_result = result = self.session.apply({"op": "edit", "label": label, "note": note})
        self._refresh_all()
        result = self.session.complete_native_context(result, self._capture_native_context())
        self.last_result = result
        return result

    def _perform(self, action, restore_focus=True):
        operation = action.get("op")
        self._sync_editor()
        before = self._capture_native_context()
        self.session.set_native_edit_context(before)
        self.last_result = result = self.session.apply(action)
        self._refresh_all()
        if operation in ("undo", "redo"):
            context = result["after"].get("native_edit_context")
            if context is not None:
                self._restore_native_context(context)
            elif restore_focus:
                self._set_focus(result["after"]["focus"])
        elif operation == "layout":
            self._restore_native_context(before)
        elif restore_focus and operation != "edit":
            self._set_focus(result["after"]["focus"])
        # X11 may not update focus_get/SEL synchronously with focus_set/tag_add.
        # Flush those queued callbacks under a mutation guard before hashing the
        # command's actual native after frame. Otherwise a later record sees the
        # right widget but redo restores the stale editor captured too early.
        previous_syncing = self.syncing
        self.syncing = True
        try:
            self.master.update_idletasks()
            self.master.update()
        finally:
            self.syncing = previous_syncing
        result = self.session.complete_native_context(result, self._capture_native_context())
        self.last_result = result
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
        if target in self._context_widgets():
            widget = self._context_widgets()[target]
        else:
            widget = self._focus_widgets()[target]
            if target == "editor":
                widget = self._context_widgets()[self._last_editable_by_marker.get(self.session.selected, "annotation-editor")]
            elif target == "timeline":
                widget = self.waveform_timeline
            elif isinstance(widget, (tuple, list)):
                widget = widget[0]
        widget.focus_set()

    def focused_target(self):
        actual = self.master.focus_get()
        for target, widgets in self._focus_widgets().items():
            candidates = widgets if isinstance(widgets, (tuple, list)) else (widgets,)
            if any(str(actual) == str(widget) for widget in candidates):
                return target, str(actual)
        return None, str(actual)

    def _on_focus_in(self, target):
        if self._restoring_native_context:
            return
        actual = self.focused_widget_id()
        if actual in ("annotation-label", "annotation-editor"):
            self._last_editable_by_marker[self.session.selected] = actual
        if self.syncing or self.session.focus == target:
            return
        self.last_result = result = self.session.apply({"op": "focus", "target": target})
        self.session.set_native_edit_context(self._capture_native_context())
        self.syncing = True
        self._set_readonly(self.announce, f"{self.session.announcement}\nUNDO {len(self.session.undo_stack)} / REDO {len(self.session.redo_stack)} / actual-focus synchronized: {target} / widget {actual}")
        self.syncing = False

    def cycle_focus(self):
        target, _widget = self.focused_target()
        current = target or self.session.focus
        order = list(core.FOCUS_ORDER)
        following = order[(order.index(current) + 1) % len(order)] if current in order else order[0]
        return self._perform({"op": "focus", "target": following})


def _focus_independent(shell, target):
    shell.master.focus_force()
    shell._set_focus(target)
    shell.master.update_idletasks()
    shell.master.update()


def _key(shell, target, sequence):
    _focus_independent(shell, target)
    if target in shell._context_widgets():
        widget = shell._context_widgets()[target]
    else:
        widgets = shell._focus_widgets()[target]
        widget = widgets[0] if isinstance(widgets, (tuple, list)) else widgets
    widget.event_generate(sequence)
    shell.master.update_idletasks()
    shell.master.update()


def _replace_note(shell, note):
    """Edit the real Text widget, then dispatch its actual KeyRelease binding."""
    shell.annotation_editor.focus_set()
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


def _real_edit_context(shell):
    values = shell._annotation_values()
    return {
        "selected_marker_id": shell.session.selected,
        "timestamp_ms": shell.session.selected_timestamp(),
        "layout": shell.session.layout,
        "actual_widget_id": shell.focused_widget_id(),
        "actual_widget_path": str(shell.master.focus_get()),
        "model_focus_category": shell.session.focus,
        "label": shell.label_entry.get(),
        "note": shell.annotation_editor.get("1.0", "end-1c"),
        **values,
        "undo_depth": len(shell.session.undo_stack),
        "redo_depth": len(shell.session.redo_stack),
    }


def _entry_render_metrics(shell):
    """Read actual character bounds, not an assumed pixels-per-char ratio."""
    widget = shell.label_entry
    shell.master.update_idletasks()
    shell.master.update()
    text = widget.get()
    visible = []
    for index in range(len(text)):
        bounds = tuple(widget.bbox(index))
        if len(bounds) != 4:
            raise AssertionError("native Entry bbox is indeterminate; direct native image review is required instead of an index-only claim")
        x, y, width, height = map(int, bounds)
        if width > 0 and height > 0 and x >= 0 and y >= 0 and x + width <= widget.winfo_width() and y + height <= widget.winfo_height():
            visible.append(index)
    last_bbox = list(map(int, widget.bbox(len(text) - 1))) if text else None
    if text and len(last_bbox) != 4:
        raise AssertionError("native Entry last-glyph bbox is indeterminate; inspect the actual PNG instead")
    return {
        "actual_bbox_supported": True,
        "widget_width_px": widget.winfo_width(),
        "widget_height_px": widget.winfo_height(),
        "insert": widget.index("insert"),
        "xview": [float(value) for value in widget.xview()],
        "visible_first_index": widget.index("@0"),
        "visible_last_index": widget.index(f"@{max(0, widget.winfo_width() - 1)}"),
        "fully_visible_first_index": visible[0] if visible else None,
        "fully_visible_last_index": visible[-1] if visible else None,
        "last_glyph_bbox_px": last_bbox,
        "last_glyph_fully_visible": bool(visible) and visible[-1] == len(text) - 1,
        "fully_visible_character_count": len(visible),
        "measurement_scope": "Actual tk Entry character and last-glyph boxes at current local font and local widget width, not a universal pixels-per-character or fractional xview claim",
    }


def _assert_entry_tail_visible(shell, step, case, record):
    metrics = record(case, step, shell)
    render = _entry_render_metrics(shell)
    metrics["entry_render"] = render
    assert render["insert"] == len(shell.label_entry.get()) == 91
    assert render["fully_visible_last_index"] == 90 and render["last_glyph_fully_visible"]
    assert render["fully_visible_first_index"] is not None and render["fully_visible_first_index"] < 90
    bbox = render["last_glyph_bbox_px"]
    assert bbox[2] > 0 and bbox[0] >= 0 and bbox[0] + bbox[2] <= render["widget_width_px"]
    return metrics


def run_focus_context_regressions():
    """Additional real Tk checks for the P1 Entry/Text editing-context failure."""
    cases = []

    def new_case(case_id):
        root = tk.Tk()
        shell = AnnotationShell(root)
        root.update_idletasks()
        root.update()
        return case_id, root, shell

    def pump(root):
        root.update_idletasks()
        root.update()

    def focus(widget, root):
        root.focus_force()
        widget.focus_set()
        pump(root)

    def event(widget, sequence, root):
        widget.event_generate(sequence)
        pump(root)

    def record(case, label, shell):
        value = _real_edit_context(shell)
        value["step"] = label
        case["steps"].append(value)
        return value

    # Entry: identity/caret is exact on undo and redo, even when redo is invoked
    # from Text. Save/undo also returns to Entry, while redo returns to Save.
    case_id, root, shell = new_case("entry-identity-caret-and-save")
    case = {"case_id": case_id, "steps": []}
    focus(shell.label_entry, root)
    shell.label_entry.icursor(4)
    assert record(case, "before Entry insertion", shell)["entry"]["insert"] == 4
    event(shell.label_entry, "<KeyPress-r>", root)
    event(shell.label_entry, "<KeyRelease-r>", root)
    assert record(case, "typed r into Entry", shell)["entry"]["insert"] == 5
    event(shell.label_entry, "<Control-z>", root)
    restored = record(case, "undo restores Entry and caret", shell)
    assert restored["actual_widget_id"] == "annotation-label" and restored["entry"]["insert"] == 4 and restored["label"] == "Door open"
    event(shell.annotation_editor, "<Control-y>", root)
    redone = record(case, "redo from Text restores Entry, not Text", shell)
    assert redone["actual_widget_id"] == "annotation-label" and redone["entry"]["insert"] == 5 and redone["label"] == "Doorr open"
    event(shell.label_entry, "<Control-s>", root)
    saved = record(case, "Ctrl+S moves to real Save button", shell)
    assert saved["actual_widget_id"] == "save-annotation" and shell.session.dirty_ids() == []
    event(shell.save_button, "<Control-z>", root)
    undone_save = record(case, "undo save restores Entry, not Text", shell)
    assert undone_save["actual_widget_id"] == "annotation-label" and undone_save["entry"]["insert"] == 5
    event(shell.annotation_editor, "<Control-y>", root)
    redone_save = record(case, "redo save restores real Save button", shell)
    assert redone_save["actual_widget_id"] == "save-annotation" and shell.session.dirty_ids() == []
    cases.append(case)
    root.destroy()

    # Entry selection and scroll are also command-frame state, including the
    # empty post-replacement selection after redo.
    case_id, root, shell = new_case("entry-selection-and-xview")
    case = {"case_id": case_id, "steps": []}
    focus(shell.label_entry, root)
    shell.label_entry.selection_range(2, 6)
    shell.label_entry.icursor(4)
    assert record(case, "Entry selection before replacement", shell)["entry"]["selection"] == [2, 6]
    event(shell.label_entry, "<KeyPress-r>", root)
    event(shell.label_entry, "<KeyRelease-r>", root)
    event(shell.label_entry, "<Control-z>", root)
    restored = record(case, "undo restores real Entry selection range and caret", shell)
    assert restored["actual_widget_id"] == "annotation-label" and restored["entry"]["selection"] == [2, 6] and restored["entry"]["insert"] == 4
    event(shell.label_entry, "<Control-y>", root)
    redone = record(case, "redo does not invent an Entry selection", shell)
    assert redone["entry"]["selection"] == [] and redone["actual_widget_id"] == "annotation-label"
    cases.append(case)
    root.destroy()

    # Text: exact LINE.COL, redo, new typing at the restored place, and an
    # abandoned redo branch cleared by a subsequent real key insertion.
    case_id, root, shell = new_case("text-caret-branch-and-empty-selection")
    case = {"case_id": case_id, "steps": []}
    focus(shell.annotation_editor, root)
    shell.annotation_editor.mark_set("insert", "1.5")
    assert record(case, "Text caret before r", shell)["text"]["insert"] == "1.5"
    event(shell.annotation_editor, "<KeyPress-r>", root)
    event(shell.annotation_editor, "<KeyRelease-r>", root)
    assert record(case, "Text caret after r", shell)["text"]["insert"] == "1.6"
    event(shell.annotation_editor, "<Control-z>", root)
    undone = record(case, "Text undo restores caret and empty SEL", shell)
    assert undone["text"]["insert"] == "1.5" and undone["text"]["selection"] == []
    event(shell.annotation_editor, "<Control-Shift-Z>", root)
    event(shell.annotation_editor, "<KeyRelease-Z>", root)
    redone = record(case, "Text redo restores caret and empty SEL", shell)
    assert redone["text"]["insert"] == "1.6" and redone["text"]["selection"] == []
    event(shell.annotation_editor, "<KeyPress-x>", root)
    event(shell.annotation_editor, "<KeyRelease-x>", root)
    branched = record(case, "new typing continues at restored position and clears redo", shell)
    assert branched["text"]["insert"] == "1.7" and branched["redo_depth"] == 0 and "Initirxal seam" in branched["note"]
    event(shell.annotation_editor, "<Control-z>", root)
    assert record(case, "abandoned redo branch undo removes x", shell)["text"]["insert"] == "1.6"
    event(shell.annotation_editor, "<KeyPress-y>", root)
    event(shell.annotation_editor, "<KeyRelease-y>", root)
    abandoned = record(case, "typing y invalidates pending redo without duplication", shell)
    assert abandoned["redo_depth"] == 0 and abandoned["text"]["insert"] == "1.7"
    cases.append(case)
    root.destroy()

    # Text selection-all: undo restores the actual SEL range and insertion after
    # rebuilding content; redo leaves the truly empty replacement selection.
    case_id, root, shell = new_case("text-tag-sel-restoration")
    case = {"case_id": case_id, "steps": []}
    focus(shell.annotation_editor, root)
    event(shell.annotation_editor, "<Control-a>", root)
    selected = record(case, "Text select-all before replacement", shell)
    assert selected["text"]["selection"] == ["1.0", "1.49"]
    event(shell.annotation_editor, "<KeyPress-r>", root)
    event(shell.annotation_editor, "<KeyRelease-r>", root)
    event(shell.annotation_editor, "<Control-z>", root)
    restored = record(case, "Text undo restores original content and SEL", shell)
    assert restored["text"]["selection"] == ["1.0", "1.49"] and restored["text"]["insert"] == "1.0"
    event(shell.annotation_editor, "<Control-y>", root)
    redone = record(case, "Text redo leaves intentionally empty SEL", shell)
    assert redone["text"]["selection"] == [] and redone["text"]["insert"] == "1.1"
    cases.append(case)
    root.destroy()

    # 91 real character insertions, per-marker cache, save/select return, and
    # Home/End with the actual long Entry horizontal view.
    case_id, root, shell = new_case("long-entry-marker-cache-home-end")
    case = {"case_id": case_id, "steps": []}
    focus(shell.label_entry, root)
    shell.label_entry.selection_range(0, "end")
    pump(root)
    long_label = "LONG LABEL " + "X" * 80
    for character in long_label:
        sequence = "<KeyPress-space>" if character == " " else f"<KeyPress-{character}>"
        event(shell.label_entry, sequence, root)
        event(shell.label_entry, sequence.replace("KeyPress", "KeyRelease"), root)
    typed = record(case, "91 characters entered with actual key events", shell)
    assert typed["label"] == long_label and typed["entry"]["insert"] == 91 and typed["undo_depth"] == 91
    event(shell.label_entry, "<Control-s>", root)
    event(shell.save_button, "<Alt-n>", root)
    away = record(case, "different marker does not share long Entry context", shell)
    assert away["selected_marker_id"] == "m-latch" and away["label"] == "Latch click" and away["entry"]["insert"] == len("Latch click")
    event(shell.waveform_timeline, "<Alt-p>", root)
    returned = record(case, "return restores m-open and cached long caret", shell)
    assert returned["selected_marker_id"] == "m-open" and returned["label"] == long_label and returned["entry"]["insert"] == 91 and returned["timestamp_ms"] == 1200
    focus(shell.label_entry, root)
    event(shell.label_entry, "<Home>", root)
    home = record(case, "long Entry Home reaches index 0", shell)
    event(shell.label_entry, "<End>", root)
    ending = record(case, "long Entry End reaches index 91 and scrolls to its tail", shell)
    assert home["entry"]["insert"] == 0 and ending["entry"]["insert"] == 91
    assert 0 <= ending["entry"]["xview"][0] <= ending["entry"]["xview"][1] <= 1
    # End must expose its real tail through both layout directions and undo/redo.
    # Bounds come from Entry.bbox, not a fixed horizontal fraction assumed from
    # font widths. Middle caret instead uses contextual xview(index), never an
    # End/value rewrite or indiscriminate xview_moveto(1).
    history_before = (len(shell.session.undo_stack), len(shell.session.redo_stack))
    event(shell.label_entry, "<Control-l>", root)
    anchored_tail = _assert_entry_tail_visible(shell, "layout to anchored keeps last glyph and surrounding tail fully visible", case, record)
    assert anchored_tail["actual_widget_id"] == "annotation-label" and anchored_tail["label"] == long_label
    event(shell.label_entry, "<Control-z>", root)
    undone_tail = _assert_entry_tail_visible(shell, "layout undo to persistent exposes long tail with INSERT at 91", case, record)
    assert undone_tail["actual_widget_id"] == "annotation-label" and undone_tail["undo_depth"] == history_before[0] and undone_tail["redo_depth"] == 1
    event(shell.label_entry, "<Control-y>", root)
    redone_tail = _assert_entry_tail_visible(shell, "layout redo to anchored exposes last glyph at its actual width", case, record)
    assert redone_tail["actual_widget_id"] == "annotation-label" and redone_tail["redo_depth"] == 0
    focus(shell.label_entry, root)
    shell.label_entry.icursor(45)
    shell.label_entry.xview_moveto(1.0)
    pump(root)
    middle_before = record(case, "middle caret at 45 before another layout/undo", shell)
    assert middle_before["entry"]["insert"] == 45
    event(shell.label_entry, "<Control-l>", root)
    middle_layout = record(case, "middle caret exposed leftward after layout without jumping to End", shell)
    middle_render = _entry_render_metrics(shell)
    middle_layout["entry_render"] = middle_render
    assert middle_layout["entry"]["insert"] == 45 and middle_render["insert"] == 45
    assert middle_render["visible_first_index"] <= 45 <= middle_render["visible_last_index"]
    event(shell.label_entry, "<Control-z>", root)
    middle_undo = record(case, "middle caret remains visible at 45 after layout undo", shell)
    middle_undo_render = _entry_render_metrics(shell)
    middle_undo["entry_render"] = middle_undo_render
    assert middle_undo["entry"]["insert"] == 45 and middle_undo_render["insert"] == 45
    assert middle_undo_render["visible_first_index"] <= 45 <= middle_undo_render["visible_last_index"]
    assert middle_undo["label"] == long_label and middle_undo["timestamp_ms"] == 1200
    cases.append(case)
    root.destroy()

    # Layout retains actual Entry focus/caret/selection/text and marker state
    # when Ctrl+L arrives from Entry rather than from a layout button.
    case_id, root, shell = new_case("layout-from-selected-entry")
    case = {"case_id": case_id, "steps": []}
    focus(shell.label_entry, root)
    shell.label_entry.selection_range(2, 6)
    shell.label_entry.icursor(4)
    before_history = (len(shell.session.undo_stack), len(shell.session.redo_stack))
    event(shell.label_entry, "<Control-l>", root)
    anchored = record(case, "persistent to anchored retains Entry and range", shell)
    assert anchored["actual_widget_id"] == "annotation-label" and anchored["entry"]["selection"] == [2, 6] and anchored["entry"]["insert"] == 4 and anchored["layout"] == "anchored-editor"
    event(shell.label_entry, "<Control-l>", root)
    persistent = record(case, "anchored to persistent retains same Entry frame", shell)
    assert persistent["actual_widget_id"] == "annotation-label" and persistent["entry"]["selection"] == [2, 6] and persistent["entry"]["insert"] == 4 and persistent["layout"] == "persistent-inspector"
    assert persistent["undo_depth"] == before_history[0] + 2 and persistent["redo_depth"] == before_history[1]
    cases.append(case)
    root.destroy()
    return cases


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
    input_context_cases = run_focus_context_regressions()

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
        "main_flow_step_count": len(steps),
        "input_context_case_count": len(input_context_cases),
        "input_context_event_record_count": sum(len(case["steps"]) for case in input_context_cases),
        "input_context_regressions": input_context_cases,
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
    print(json.dumps({"state": "runtime-tools-present-not-a-ui-pass", "tcl_tk_patchlevel": patchlevel, "requires": "xvfb-run -d -s '-screen 0 1600x1200x24' python3 demo/native.py --smoke --output-root ..."}, sort_keys=True))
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
