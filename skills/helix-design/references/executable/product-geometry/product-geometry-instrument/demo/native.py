#!/usr/bin/env python3
"""Original native Tk shell for the K3 contact interval analyzer."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
sys.dont_write_bytecode = True
import tkinter as tk
from tkinter import ttk

import core

WIDGET_ROLES = (
    "waveform", "readout", "select-sample", "zoom-in", "zoom-out",
    "switch-layout", "role-table", "sample-table", "previous-sample", "next-sample",
)


class InstrumentShell(tk.Tk):
    """Real desktop widgets bound to the deterministic core; no SVG viewer substitute."""
    def __init__(self, layout="waveform-first"):
        super().__init__()
        self.withdraw()
        self.title("K3 contact interval analyzer — original synthetic acquisition")
        self.geometry("1180x900")
        self.minsize(900, 900)
        self.model = core.InstrumentModel(core.load_fixture(Path(__file__).with_name("fixture.json")), layout)
        self._updating = False
        self._wrap_after = None
        self.time_var = tk.StringVar()
        self.voltage_var = tk.StringVar()
        self.selection_var = tk.StringVar()
        self.zoom_var = tk.StringVar()
        self.status_var = tk.StringVar()
        self.layout_var = tk.StringVar()
        self.style = ttk.Style(self)
        self.style.configure("Readout.TLabel", font=("TkFixedFont", 20, "bold"))
        self.style.configure("Voltage.TLabel", font=("TkFixedFont", 16, "bold"))
        self.style.configure("Meta.TLabel", font=("TkDefaultFont", 9))
        self.style.configure("Status.TLabel", foreground="#33454f")
        self._build()
        self._bind_keys()
        self.apply_wrap()
        self.refresh()
        self.update_idletasks()
        self.deiconify()

    def _build(self):
        instrument = self.model.fixture["instrument"]
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)
        header = ttk.Frame(self, padding=(14, 12, 14, 6))
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(0, weight=1)
        ttk.Label(header, text=instrument["name"] + " / " + instrument["revision"] + " / 250 us", font=("TkDefaultFont", 15, "bold")).grid(row=0, column=0, sticky="w")
        self.channel_label = ttk.Label(header, text=instrument["channel_label"])
        self.channel_label.grid(row=1, column=0, sticky="ew", pady=(4, 0))
        self.description_label = ttk.Label(header, text=instrument["description"], style="Status.TLabel")
        self.description_label.grid(row=2, column=0, sticky="ew")

        controls = ttk.Frame(self, padding=(14, 4))
        controls.grid(row=1, column=0, sticky="ew")
        controls.columnconfigure(2, weight=1)
        self.previous_sample = ttk.Button(controls, text="Previous sample", command=self.previous)
        self.previous_sample.grid(row=0, column=0, sticky="w", padx=(0, 6), pady=2)
        self.next_sample = ttk.Button(controls, text="Next sample", command=self.next)
        self.next_sample.grid(row=0, column=1, sticky="w", padx=(0, 6), pady=2)
        self.sample_selector = ttk.Combobox(controls, state="readonly", width=34, values=self.sample_values())
        self.sample_selector.grid(row=0, column=2, sticky="ew", pady=2)
        self.zoom_in = ttk.Button(controls, text="Zoom in to 200%", command=self.zoom_in_action)
        self.zoom_in.grid(row=1, column=0, sticky="ew", padx=(0, 6), pady=2)
        self.zoom_out = ttk.Button(controls, text="Zoom out to 100%", command=self.zoom_out_action)
        self.zoom_out.grid(row=1, column=1, sticky="ew", padx=(0, 6), pady=2)
        self.switch_layout = ttk.Button(controls, text="Switch number/waveform priority", command=self.switch)
        self.switch_layout.grid(row=1, column=2, sticky="ew", pady=2)

        self.content = ttk.Frame(self, padding=(14, 6))
        self.content.grid(row=2, column=0, sticky="nsew")
        self.content.columnconfigure(0, weight=3, uniform="inspection")
        self.content.columnconfigure(1, weight=2, uniform="inspection")
        self.content.rowconfigure(0, weight=2)
        self.content.rowconfigure(1, weight=2)
        self.content.rowconfigure(2, weight=2)

        self.waveform_panel = ttk.LabelFrame(self.content, text="Acquired voltage / exact samples")
        self.waveform_panel.columnconfigure(0, weight=1)
        self.waveform_panel.rowconfigure(0, weight=1, minsize=160)
        self.waveform = tk.Canvas(self.waveform_panel, background="#ffffff", highlightthickness=1, highlightbackground="#71818a", takefocus=True, width=640, height=220)
        self.waveform.grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
        self.waveform.bind("<Configure>", lambda event: self.draw_waveform())
        self.waveform.bind("<Button-1>", self.canvas_select)

        self.readout = ttk.LabelFrame(self.content, text="Selected measurement", padding=4)
        ttk.Label(self.readout, textvariable=self.time_var, style="Readout.TLabel", anchor="e").pack(fill="x")
        ttk.Label(self.readout, textvariable=self.voltage_var, style="Voltage.TLabel", anchor="e").pack(fill="x", pady=(0, 4))
        self.selection_label = ttk.Label(self.readout, textvariable=self.selection_var, style="Meta.TLabel")
        self.selection_label.pack(fill="x", anchor="w")
        self.zoom_label = ttk.Label(self.readout, textvariable=self.zoom_var, style="Meta.TLabel")
        self.zoom_label.pack(fill="x", anchor="w", pady=(2, 0))

        self.sample_panel = ttk.LabelFrame(self.content, text="Sample table / redundant states")
        self.sample_panel.columnconfigure(0, weight=1)
        self.sample_panel.rowconfigure(0, weight=1)
        self.sample_table = ttk.Treeview(self.sample_panel, columns=("time", "voltage", "state"), show="headings", selectmode="browse")
        for column, label, width, anchor in (("time", "Time (ms)", 100, "e"), ("voltage", "Voltage (mV)", 100, "e"), ("state", "Threshold state", 110, "w")):
            self.sample_table.heading(column, text=label)
            self.sample_table.column(column, width=width, anchor=anchor, stretch=True)
        self.sample_table.grid(row=0, column=0, sticky="nsew")
        sample_scroll = ttk.Scrollbar(self.sample_panel, orient="vertical", command=self.sample_table.yview)
        sample_scroll.grid(row=0, column=1, sticky="ns")
        self.sample_table.configure(yscrollcommand=sample_scroll.set)
        self.sample_table.tag_configure("low", foreground="#075d72")
        self.sample_table.tag_configure("transition", foreground="#765200")
        self.sample_table.tag_configure("high", foreground="#20292f")
        for sample in self.model.samples:
            reading = core.format_reading(sample)
            self.sample_table.insert("", "end", iid=f"sample-{sample['index']}", values=(reading["time_ms"], reading["voltage_mv"], sample["state"]), tags=(sample["state"],))
        self.sample_table.bind("<<TreeviewSelect>>", self.table_select)
        self.sample_selector.bind("<<ComboboxSelected>>", self.combo_select)

        self.role_panel = ttk.LabelFrame(self.content, text="One-to-one measurement roles")
        self.role_panel.columnconfigure(0, weight=1)
        self.role_panel.rowconfigure(0, weight=1)
        self.role_table = ttk.Treeview(self.role_panel, columns=("primitive", "numeric"), show="headings", selectmode="browse")
        for column, label, width in (("primitive", "Owned primitive", 260), ("numeric", "Numeric role", 285)):
            self.role_table.heading(column, text=label)
            self.role_table.column(column, width=width, anchor="w", stretch=False)
        self.role_table.grid(row=0, column=0, sticky="nsew")
        role_scroll = ttk.Scrollbar(self.role_panel, orient="vertical", command=self.role_table.yview)
        role_scroll.grid(row=0, column=1, sticky="ns")
        role_scroll_x = ttk.Scrollbar(self.role_panel, orient="horizontal", command=self.role_table.xview)
        role_scroll_x.grid(row=1, column=0, sticky="ew")
        self.role_table.configure(yscrollcommand=role_scroll.set, xscrollcommand=role_scroll_x.set)
        for role in self.model.fixture["measurement_roles"]:
            self.role_table.insert("", "end", iid=role["id"], values=(role["primitive"], role["numeric_role"]))

        self.footer = ttk.Frame(self, padding=(14, 5, 14, 12))
        footer = self.footer
        footer.grid(row=3, column=0, sticky="ew")
        footer.columnconfigure(0, weight=1)
        self.note_label = ttk.Label(footer, text=instrument["inspection_note"], style="Status.TLabel")
        self.note_label.grid(row=0, column=0, sticky="ew")
        ttk.Label(footer, textvariable=self.layout_var).grid(row=1, column=0, sticky="w", pady=(5, 0))
        ttk.Label(footer, textvariable=self.status_var).grid(row=2, column=0, sticky="w")
        self.bind("<Configure>", self.schedule_wrap)
        self.layout_panels()

    def schedule_wrap(self, event):
        if event.widget is self and self._wrap_after is None:
            self._wrap_after = self.after_idle(self.apply_wrap)

    def apply_wrap(self):
        self._wrap_after = None
        width = max(300, self.winfo_width() - 40)
        for label in (self.note_label, self.channel_label, self.description_label):
            if int(label.cget("wraplength") or 0) != width:
                label.configure(wraplength=width)

    def sample_values(self):
        return [f"{sample['index']:02d} / {core.format_reading(sample)['time_ms']} ms / {sample['voltage_mv']} mV / {sample['state']}" for sample in self.model.samples]

    def _bind_keys(self):
        self.bind("<Left>", lambda event: self.previous())
        self.bind("<Right>", lambda event: self.next())
        self.bind("<Home>", lambda event: self.select(0))
        self.bind("<End>", lambda event: self.select(len(self.model.samples) - 1))
        self.bind("<Control-plus>", lambda event: self.zoom_in_action())
        self.bind("<Control-equal>", lambda event: self.zoom_in_action())
        self.bind("<Control-minus>", lambda event: self.zoom_out_action())

    def layout_panels(self):
        for panel in (self.waveform_panel, self.readout, self.sample_panel, self.role_panel):
            panel.grid_forget()
        for row in range(3):
            self.content.rowconfigure(row, weight=0, minsize=0)
        common = {"sticky": "nsew", "padx": 5, "pady": 5}
        if self.model.layout == "waveform-first":
            self.content.rowconfigure(0, weight=2, minsize=180)
            self.content.rowconfigure(1, weight=1, minsize=130)
            self.content.rowconfigure(2, weight=1, minsize=130)
            self.waveform_panel.grid(row=0, column=0, **common)
            self.readout.grid(row=0, column=1, **common)
            self.sample_panel.grid(row=1, column=0, rowspan=2, **common)
            self.role_panel.grid(row=1, column=1, rowspan=2, **common)
        else:
            self.content.rowconfigure(0, weight=2, minsize=200)
            self.content.rowconfigure(1, weight=2, minsize=180)
            self.readout.grid(row=0, column=0, **common)
            self.waveform_panel.grid(row=0, column=1, **common)
            self.sample_panel.grid(row=1, column=0, **common)
            self.role_panel.grid(row=1, column=1, **common)
        self.layout_var.set(f"Structure: {self.model.layout}. Same 33 samples, five roles and selection in both.")

    def previous(self):
        self.model.previous_sample()
        self.refresh("Previous sample")

    def next(self):
        self.model.next_sample()
        self.refresh("Next sample")

    def select(self, index):
        self.model.select_sample(index)
        self.refresh(f"Selected sample {index}")

    def zoom_in_action(self):
        self.model.zoom_in()
        self.refresh("Zoomed to exact 200%; canonical points unchanged")

    def zoom_out_action(self):
        self.model.zoom_out()
        self.refresh("Zoomed to 100%; canonical points unchanged")

    def switch(self):
        self.model.set_layout("number-first" if self.model.layout == "waveform-first" else "waveform-first")
        self.layout_panels()
        self.refresh("Changed structure only; acquisition unchanged")

    def combo_select(self, event):
        if not self._updating and self.sample_selector.current() != self.model.selected_index:
            self.select(self.sample_selector.current())

    def table_select(self, event):
        if self._updating:
            return
        selected = self.sample_table.selection()
        if selected:
            index = int(selected[0].split("-")[-1])
            if index != self.model.selected_index:
                self.select(index)

    def canvas_select(self, event):
        width, height = max(240, self.waveform.winfo_width()), max(120, self.waveform.winfo_height())
        margin_x = 28
        if not 0 <= event.x <= width:
            return
        scale_x, translate_x = self.model.view_transform_exact()
        canonical_x = core.D(event.x - margin_x) * 120 / core.D(width - margin_x * 2)
        source_x = (canonical_x - translate_x) / scale_x
        index = int((source_x * 32 / 120).to_integral_value(rounding="ROUND_HALF_EVEN"))
        index = max(self.model.start_index, min(self.model.start_index + self.model.window_samples - 1, index))
        self.select(index)
        self.waveform.focus_set()

    def refresh(self, action="Ready"):
        sample = self.model.samples[self.model.selected_index]
        reading = core.format_reading(sample)
        self._updating = True
        self.time_var.set(reading["time_ms"] + " ms")
        self.voltage_var.set(reading["voltage_mv"] + " mV")
        self.selection_var.set(f"Sample {sample['index']:02d} / {sample['state']} / source {sample['time_us']} us")
        self.zoom_var.set(f"{self.model.window_samples} samples / {self.model.snapshot_without_svg()['zoom_percent']}% / start {self.model.start_index}")
        self.sample_selector.current(self.model.selected_index)
        iid = f"sample-{self.model.selected_index}"
        self.sample_table.selection_set(iid)
        self.sample_table.see(iid)
        self.status_var.set(action + f"; selected index {self.model.selected_index}.")
        self._updating = False
        self.draw_waveform()

    def draw_waveform(self):
        width, height = max(240, self.waveform.winfo_width()), max(120, self.waveform.winfo_height())
        geometry = core.native_canvas_geometry(self.model, width, height)
        canvas = self.waveform
        canvas.delete("all")
        canvas.create_text(8, geometry["high_threshold_y"] - 7, text="2000 mV", anchor="w", fill="#33454f", tags=("high-label",))
        canvas.create_text(8, height - 10, text="800 mV", anchor="w", fill="#33454f")
        canvas.create_line(28, geometry["high_threshold_y"], width - 28, geometry["high_threshold_y"], fill="#71818a", dash=(6, 4))
        canvas.create_line(28, geometry["low_threshold_y"], width - 28, geometry["low_threshold_y"], fill="#71818a", dash=(6, 4))
        if geometry["waveform_points"]:
            canvas.create_line(*geometry["waveform_points"], fill="#075d72", width=2, joinstyle="round")
        x, y = geometry["selected_point"]
        canvas.create_line(x, 20, x, height - 20, fill="#a33b24", dash=(3, 3))
        canvas.create_oval(x - 5, y - 5, x + 5, y + 5, outline="#a33b24", width=2, fill="#ffffff")
        canvas.create_text(width - 8, 8, text=f"sample {self.model.selected_index:02d} / {self.model.window_samples} shown / {self.model.snapshot_without_svg()['zoom_percent']}%", anchor="e", fill="#20292f", tags=("wave-status",))

    def smoke_report(self):
        """Drive actual Tk controls and native geometry; never invoked by required headless verification."""
        self.update()
        initial = {
            "selected_index": self.model.selected_index, "root_size": [self.winfo_width(), self.winfo_height()],
            "canvas_size": [self.waveform.winfo_width(), self.waveform.winfo_height()],
            "canonical_path_sha256": core.sha256_bytes(self.model.canonical["path"].encode("ascii")),
        }
        # Three real native button invocations reach sample 10 from the initial sample 7.
        for _ in range(3):
            self.next_sample.invoke()
            self.update_idletasks()
        self.zoom_in.invoke()
        self.update()
        zoomed = core.native_canvas_geometry(self.model, max(240, self.waveform.winfo_width()), max(120, self.waveform.winfo_height()))
        if self.model.selected_index != 10 or self.model.window_samples != 8 or zoomed["visible_sample_indices"] != list(range(6, 14)):
            raise AssertionError("native selection/zoom did not reach sample 10 and exact 6..13 window")
        if len(zoomed["waveform_points"]) != 8:
            raise AssertionError("native canvas omitted a visible sample")
        selected_text = self.time_var.get() + " / " + self.voltage_var.get()
        if selected_text != "2.50 ms / 650 mV":
            raise AssertionError(f"native readout mismatch: {selected_text}")
        self.switch_layout.invoke()
        self.geometry("900x900")
        self.update()
        if self.model.layout != "number-first" or self.role_table.get_children() != tuple(role["id"] for role in self.model.fixture["measurement_roles"]):
            raise AssertionError("native structural switch or role table mismatch")
        self.zoom_out.invoke()
        self.sample_table.selection_set("sample-20")
        self.sample_table.event_generate("<<TreeviewSelect>>")
        self.update()
        if self.model.selected_index != 20 or self.model.start_index != 5:
            raise AssertionError("native Treeview selection did not preserve exact sample/window mapping")
        final = self.model.snapshot_without_svg()
        if len(self.sample_table.get_children()) != 33 or self.time_var.get() != "5.00 ms" or self.voltage_var.get() != "3300 mV":
            raise AssertionError("native sample table/readout mismatch after selection")
        if self.waveform.winfo_width() < 240 or self.waveform.winfo_height() < 140:
            raise AssertionError(f"native resize collapsed the waveform: {self.waveform.winfo_width()} x {self.waveform.winfo_height()}")
        if self.switch_layout.winfo_rootx() + self.switch_layout.winfo_width() > self.winfo_rootx() + self.winfo_width():
            raise AssertionError("native smallest-window controls exceed the root bounds")
        if self.role_table.xview()[1] >= 1.0:
            raise AssertionError("long role columns unexpectedly lack their horizontal access path at minimum width")
        root_left, root_top = self.winfo_rootx(), self.winfo_rooty()
        root_right, root_bottom = root_left + self.winfo_width(), root_top + self.winfo_height()
        for panel in (self.waveform_panel, self.readout, self.sample_panel, self.role_panel):
            if not panel.winfo_ismapped() or panel.winfo_rootx() < root_left or panel.winfo_rooty() < root_top or panel.winfo_rootx() + panel.winfo_width() > root_right + 1 or panel.winfo_rooty() + panel.winfo_height() > root_bottom + 1:
                raise AssertionError(f"native panel is clipped outside the root: {panel}; root={(root_left, root_top, root_right, root_bottom)}; panel={(panel.winfo_rootx(), panel.winfo_rooty(), panel.winfo_width(), panel.winfo_height())}; footer={self.footer.winfo_rooty()}; content={self.content.winfo_rooty(), self.content.winfo_height()}")
        if self.waveform_panel.winfo_rooty() + self.waveform_panel.winfo_height() > self.footer.winfo_rooty():
            raise AssertionError("native waveform panel overlaps footer content")
        for label in (self.selection_label, self.zoom_label):
            if not label.winfo_ismapped() or label.winfo_height() < label.winfo_reqheight() or label.winfo_rooty() + label.winfo_height() > self.readout.winfo_rooty() + self.readout.winfo_height():
                raise AssertionError(f"native readout metadata is clipped: {label}; allocated/requested={label.winfo_height()}/{label.winfo_reqheight()}")
        high_box, status_box = self.waveform.bbox("high-label"), self.waveform.bbox("wave-status")
        if high_box and status_box and high_box[0] < status_box[2] and high_box[2] > status_box[0] and high_box[1] < status_box[3] and high_box[3] > status_box[1]:
            raise AssertionError("native high-threshold and zoom labels overlap")
        return {
            "check_id": "native-product-geometry-instrument-smoke", "state": "pass",
            "runtime": {"python": sys.version.split()[0], "tk": self.tk.call("info", "patchlevel"), "adapter": "tkinter"},
            "native_execution": "executed real Tk root, Canvas, Combobox/Treeview and Button inputs on the host display",
            "initial": initial, "zoomed": {"selected_index": 10, "window_samples": 8, "zoom_percent": "200", "visible_sample_indices": zoomed["visible_sample_indices"], "waveform_point_count": len(zoomed["waveform_points"]), "readout": selected_text},
            "final": {"layout": self.model.layout, "selected_index": 20, "start_index": self.model.start_index, "readout": self.time_var.get() + " / " + self.voltage_var.get(), "root_size": [self.winfo_width(), self.winfo_height()], "canvas_size": [self.waveform.winfo_width(), self.waveform.winfo_height()], "sample_rows": len(self.sample_table.get_children()), "role_rows": len(self.role_table.get_children()), "selected_state": final["selected_sample"]["state"]},
            "canonical_path_sha256": core.sha256_bytes(self.model.canonical["path"].encode("ascii")),
            "capture_status": "not_run; native execution and widget measurements are not a screenshot or assistive-technology review",
            "physical_measurement_status": "unavailable; no electrical device or physical acquisition was exercised",
        }


def probe():
    try:
        root = tk.Tk()
        root.withdraw()
        result = {"state": "available", "tk": root.tk.call("info", "patchlevel"), "adapter": "tkinter"}
        root.destroy()
        print(json.dumps(result, sort_keys=True))
        return 0
    except tk.TclError as exc:
        print(json.dumps({"state": "unavailable", "reason": str(exc)}, sort_keys=True))
        return 3


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--layout", choices=core.LAYOUTS, default="waveform-first")
    parser.add_argument("--probe", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    if args.probe:
        raise SystemExit(probe())
    shell = InstrumentShell(args.layout)
    if args.smoke:
        try:
            report = shell.smoke_report()
        finally:
            shell.destroy()
        payload = json.dumps(report, indent=2, sort_keys=True) + "\n"
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(payload, encoding="utf-8")
        print(payload, end="")
    else:
        if args.output:
            parser.error("--output requires --smoke")
        shell.mainloop()


if __name__ == "__main__":
    main()
