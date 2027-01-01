#!/usr/bin/env python3
"""Original persistent Tk scene controller; all actions call core.apply_event."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys
import tkinter as tk
from tkinter import ttk

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import core

NATIVE_MAIN_FLOW = (
    "scene-viewport", "quality-controls", "select-view", "select-quality", "keyboard-orbit",
    "pointer-begin", "pointer-orbit", "pointer-end", "execute-command", "reset-scene", "dispatch",
)
PALETTE = {
    "ground": "#07171e", "panel": "#0b2029", "line": "#31505a",
    "ink": "#e2ece5", "muted": "#9db6ba", "amber": "#f3bd62", "coral": "#e2ab9d",
}


class SceneController(tk.Tk):
    """Actual native widgets; test hooks dispatch real Tk events, not model shortcuts."""

    def __init__(self, fixture=None, events=None):
        super().__init__()
        self.fixture = fixture or core.load_fixture(HERE / "fixture.json")
        self.events = events if events is not None else json.loads((HERE / "inspection-trace.json").read_text(encoding="utf-8"))
        self.state = core.initial_state(self.fixture)
        self.trace = [{"index": 0, "event": {"type": "reset"}, "state": dict(self.state)}]
        self.native_observations = []
        self._pointer_anchor = None
        self.title("Calder C3 / Scene controller")
        self.geometry("1440x1100")
        self.minsize(1280, 1000)
        self.configure(background=PALETTE["ground"])
        self.view_variable = tk.StringVar(value=self.state["view"])
        self.quality_variable = tk.StringVar(value=self.state["quality"])
        self.command_variable = tk.StringVar()
        self.status_variable = tk.StringVar()
        self.state_variable = tk.StringVar()
        self.explanation_variable = tk.StringVar()
        self._configure_style()
        self._build_layout()
        self._bind_inputs()
        self.draw_scene()
        self.update_controls()

    def _configure_style(self):
        style = ttk.Style(self)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure("Scene.TFrame", background=PALETTE["ground"])
        style.configure("Panel.TFrame", background=PALETTE["panel"])
        style.configure("Scene.TLabel", background=PALETTE["ground"], foreground=PALETTE["ink"], font=("TkDefaultFont", 11))
        style.configure("Panel.TLabel", background=PALETTE["panel"], foreground=PALETTE["ink"], font=("TkDefaultFont", 11))
        style.configure("Muted.Panel.TLabel", background=PALETTE["panel"], foreground=PALETTE["muted"], font=("TkDefaultFont", 10))
        style.configure("Title.Panel.TLabel", background=PALETTE["panel"], foreground=PALETTE["ink"], font=("TkDefaultFont", 20, "bold"))
        style.configure("Accent.Panel.TLabel", background=PALETTE["panel"], foreground=PALETTE["amber"], font=("TkDefaultFont", 12, "bold"))
        style.configure("Scene.TRadiobutton", background=PALETTE["panel"], foreground=PALETTE["ink"], padding=(8, 7))
        style.map("Scene.TRadiobutton", background=[("selected", PALETTE["line"])], foreground=[("selected", PALETTE["amber"])])
        style.configure("Scene.TButton", background=PALETTE["line"], foreground=PALETTE["ink"], padding=(10, 8))
        style.map("Scene.TButton", background=[("active", PALETTE["amber"])], foreground=[("active", PALETTE["ground"])])

    def _build_layout(self):
        outer = ttk.Frame(self, style="Scene.TFrame", padding=18)
        outer.pack(fill="both", expand=True)
        header = ttk.Frame(outer, style="Scene.TFrame")
        header.pack(fill="x", pady=(0, 14))
        ttk.Label(header, text="CALDER C3 / NATIVE SCENE CONTROLLER", style="Scene.TLabel", font=("TkDefaultFont", 11, "bold")).pack(anchor="w")
        ttk.Label(header, text="Inspect the explanation. Keep the controls.", style="Scene.TLabel", font=("TkDefaultFont", 23, "bold")).pack(anchor="w", pady=(3, 0))
        body = ttk.Frame(outer, style="Scene.TFrame")
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=3)
        body.columnconfigure(1, weight=2)
        body.rowconfigure(0, weight=1)
        left = ttk.Frame(body, style="Panel.TFrame", padding=12)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        left.rowconfigure(0, weight=1)
        left.columnconfigure(0, weight=1)
        self.scene_viewport = tk.Canvas(left, name="scene_viewport", background=PALETTE["panel"], highlightthickness=1, highlightbackground=PALETTE["line"], takefocus=1, cursor="fleur")
        self.scene_viewport.grid(row=0, column=0, sticky="nsew")
        self.control_hint = ttk.Label(left, text="Drag to orbit · arrows orbit · +/− zoom · 1/2/3 quality · R reset", style="Muted.Panel.TLabel", wraplength=620)
        self.control_hint.grid(row=1, column=0, sticky="ew", pady=(10, 0))
        side = ttk.Frame(body, style="Panel.TFrame", padding=18)
        side.grid(row=0, column=1, sticky="nsew")
        ttk.Label(side, text="Current explanation", style="Accent.Panel.TLabel").pack(anchor="w")
        self.explanation_label = ttk.Label(side, style="Title.Panel.TLabel", wraplength=350, justify="left")
        self.explanation_label.pack(anchor="w", pady=(8, 12))
        self.explanation_body = ttk.Label(side, style="Muted.Panel.TLabel", wraplength=420, justify="left")
        self.explanation_body.pack(anchor="w", pady=(0, 16))
        self.view_controls = ttk.LabelFrame(side, text="View", style="Panel.TFrame")
        self.view_controls.pack(fill="x", pady=(0, 12))
        for view in self.fixture["views"]:
            button = ttk.Radiobutton(self.view_controls, name=f"view_{view['id']}", text=f"{view['step']}  {view['label']}", value=view["id"], variable=self.view_variable, style="Scene.TRadiobutton", command=lambda selected=view["id"]: self.select_view(selected))
            button.pack(anchor="w", fill="x")
        self.quality_controls = ttk.LabelFrame(side, text="Quality / tessellation", style="Panel.TFrame")
        self.quality_controls.pack(fill="x", pady=(0, 12))
        for quality in core.QUALITIES:
            settings = self.fixture["quality_tiers"][quality]
            button = ttk.Radiobutton(self.quality_controls, name=f"quality_{quality}", text=f"{quality} / {settings['route_segments']} route segments", value=quality, variable=self.quality_variable, style="Scene.TRadiobutton", command=lambda selected=quality: self.select_quality(selected))
            button.pack(anchor="w", fill="x")
        self.state_label = ttk.Label(side, textvariable=self.state_variable, style="Muted.Panel.TLabel", justify="left", wraplength=420)
        self.state_label.pack(anchor="w", pady=(8, 0))
        command_row = ttk.Frame(outer, style="Scene.TFrame")
        command_row.pack(fill="x", pady=(12, 0))
        self.command_entry = ttk.Entry(command_row, name="command_entry", textvariable=self.command_variable)
        self.command_entry.pack(side="left", fill="x", expand=True, padx=(0, 8), ipady=5)
        self.execute_button = tk.Button(command_row, name="execute_command", text="Run command", command=self.execute_command, background=PALETTE["line"], foreground=PALETTE["ink"], activebackground=PALETTE["amber"], activeforeground=PALETTE["ground"], relief="solid", borderwidth=1, padx=14, pady=7)
        self.execute_button.pack(side="left", padx=(0, 8))
        self.reset_button = tk.Button(command_row, name="reset_scene", text="Reset scene", command=self.reset_scene, background=PALETTE["line"], foreground=PALETTE["ink"], activebackground=PALETTE["amber"], activeforeground=PALETTE["ground"], relief="solid", borderwidth=1, padx=14, pady=7)
        self.reset_button.pack(side="left")
        ttk.Label(command_row, text="view flow · quality detail · right · zoom 1 · reset", style="Scene.TLabel").pack(side="left", padx=(12, 0))
        self.status_label = ttk.Label(outer, textvariable=self.status_variable, style="Scene.TLabel", wraplength=1350)
        self.status_label.pack(fill="x", pady=(8, 0))

    def _bind_inputs(self):
        for key in ("Left", "Right", "Up", "Down"):
            self.bind(f"<Key-{key}>", self.keyboard_orbit)
        self.bind("<Key-plus>", lambda event: self.keyboard_zoom(event, 1))
        self.bind("<Key-equal>", lambda event: self.keyboard_zoom(event, 1))
        self.bind("<Key-minus>", lambda event: self.keyboard_zoom(event, -1))
        self.bind("<Key-r>", self.keyboard_reset)
        for index, quality in enumerate(core.QUALITIES, 1):
            self.bind(f"<Key-{index}>", lambda event, selected=quality: self.keyboard_quality(event, selected))
        self.scene_viewport.bind("<ButtonPress-1>", self.pointer_begin)
        self.scene_viewport.bind("<B1-Motion>", self.pointer_orbit)
        self.scene_viewport.bind("<ButtonRelease-1>", self.pointer_end)
        self.command_entry.bind("<Return>", self.execute_command)
        self.scene_viewport.bind("<Configure>", lambda event: self.draw_scene())

    def dispatch(self, event, source):
        self.state = core.apply_event(self.fixture, self.state, event)
        record = {"index": len(self.trace), "event": event, "state": self.state, "source": source}
        self.trace.append(record)
        self.native_observations.append({"source": source, "event_type": event["type"], "revision": self.state["revision"]})
        self.draw_scene()
        self.update_controls()
        return self.state

    def select_view(self, selected):
        return self.dispatch({"type": "select_view", "view": selected}, "view_radiobutton")

    def select_quality(self, selected):
        return self.dispatch({"type": "select_quality", "quality": selected}, "quality_radiobutton")

    def shortcut_blocked(self):
        focused = self.focus_get()
        editable_classes = {"Entry", "TEntry", "Text", "TCombobox", "Spinbox"}
        return focused is not None and focused.winfo_class() in editable_classes

    def keyboard_orbit(self, event):
        if self.shortcut_blocked():
            return "break"
        self.dispatch({"type": "key_orbit", "key": event.keysym}, "keyboard")
        return "break"

    def keyboard_zoom(self, event, steps):
        if self.shortcut_blocked():
            return "break"
        self.zoom_scene(steps)
        return "break"

    def keyboard_quality(self, event, selected):
        if self.shortcut_blocked():
            return "break"
        self.select_quality(selected)
        return "break"

    def keyboard_reset(self, event=None):
        if self.shortcut_blocked():
            return "break"
        self.reset_scene()
        return "break"

    def zoom_scene(self, steps):
        return self.dispatch({"type": "zoom", "steps": steps}, "keyboard_or_command")

    def pointer_begin(self, event):
        self.scene_viewport.focus_set()
        self._pointer_anchor = (event.x, event.y)
        return self.dispatch({"type": "pointer_begin", "x": event.x, "y": event.y}, "pointer")

    def pointer_orbit(self, event):
        # Screen-event anchoring stays in the adapter, never in normalized model state.
        gesture = self.state["gesture"]
        if gesture is None or self._pointer_anchor is None:
            return None
        dx = event.x - self._pointer_anchor[0]
        dy = event.y - self._pointer_anchor[1]
        self._pointer_anchor = (event.x, event.y)
        return self.dispatch({"type": "pointer_drag", "dx": dx, "dy": dy}, "pointer")

    def pointer_end(self, event=None):
        return self.dispatch({"type": "pointer_end"}, "pointer")

    def execute_command(self, event=None):
        text = self.command_variable.get().strip()
        parts = text.split()
        if not parts:
            self.status_variable.set("Enter a command such as ‘view flow’ or ‘quality detail’.")
            return None
        command, arguments = parts[0].lower(), parts[1:]
        if command == "view" and len(arguments) == 1:
            normalized = {"type": "select_view", "view": arguments[0]}
        elif command == "quality" and len(arguments) == 1:
            normalized = {"type": "select_quality", "quality": arguments[0]}
        elif command in ("left", "right", "up", "down") and not arguments:
            normalized = {"type": "key_orbit", "key": command.title()}
        elif command == "zoom" and len(arguments) == 1:
            normalized = {"type": "zoom", "steps": int(arguments[0])}
        elif command == "reset" and not arguments:
            normalized = {"type": "reset"}
        elif command == "begin" and len(arguments) == 2:
            normalized = {"type": "pointer_begin", "x": int(arguments[0]), "y": int(arguments[1])}
        elif command == "drag" and len(arguments) == 2:
            normalized = {"type": "pointer_drag", "dx": int(arguments[0]), "dy": int(arguments[1])}
        elif command == "end" and not arguments:
            normalized = {"type": "pointer_end"}
        else:
            raise core.ControllerContractError(f"unrecognized command: {text}")
        state = self.dispatch(normalized, "command_entry")
        self.command_variable.set("")
        return state

    def reset_scene(self):
        self.view_variable.set("overview")
        self.quality_variable.set("balanced")
        self._pointer_anchor = None
        return self.dispatch({"type": "reset"}, "reset_button")

    def run_recorded_event(self, event):
        """Playback uses the same dispatch seam as widgets; optional checks prefer real Tk events."""
        return self.dispatch(event, "recorded_event")

    def update_controls(self):
        selected = next(view for view in self.fixture["views"] if view["id"] == self.state["view"])
        self.view_variable.set(self.state["view"])
        self.quality_variable.set(self.state["quality"])
        self.explanation_label.configure(text=selected["title"])
        self.explanation_body.configure(text=selected["body"] + "\n\n" + selected["callout"])
        camera = self.state["camera"]
        self.state_variable.set(f"Revision {self.state['revision']} · {self.state['quality']}\nYaw {camera['yaw']:g}° · pitch {camera['pitch']:g}° · zoom {camera['zoom']:g}×\nGesture: {self.state['gesture'] or 'none'}\nLast action: {self.state['last_action']}")
        interruption = f" · {self.state['interruption']}" if self.state["interruption"] else ""
        self.status_variable.set(f"Scene: {selected['step']} / {selected['label']} · {PALETTE['ground']} original geometry · six ports{interruption}")

    def project(self, point, width, height):
        camera = self.state["camera"]
        yaw, pitch = math.radians(camera["yaw"]), math.radians(camera["pitch"])
        x, y, z = point
        x1 = math.cos(yaw) * x + math.sin(yaw) * z
        z2 = -math.sin(yaw) * x + math.cos(yaw) * z
        y2 = math.cos(pitch) * y - math.sin(pitch) * z2
        scale = min(width / 4.6, height / 3.3) * camera["zoom"]
        return (width / 2 + x1 * scale, height / 2 - y2 * scale)

    def draw_scene(self):
        canvas = self.scene_viewport
        if not canvas.winfo_exists():
            return
        width, height = max(canvas.winfo_width(), 400), max(canvas.winfo_height(), 320)
        canvas.delete("all")
        canvas.create_rectangle(0, 0, width, height, fill=PALETTE["panel"], outline="")
        selected = next(view for view in self.fixture["views"] if view["id"] == self.state["view"])
        canvas.create_text(24, 24, text=f"{selected['step']} / {selected['title']}", fill=PALETTE["ink"], font=("TkDefaultFont", 15, "bold"), anchor="nw", width=width - 48)
        boxes = [
            ((-1.20, 0, 0), (0.46, 0.48, 0.74), "#397d86", "inlet"),
            ((-0.10, 0, 0), (1.55, 0.84, 1.15), "#173843" if self.state["view"] == "service" else "#245762", "mixing-volume"),
            ((1.13, 0, 0), (0.42, 0.92, 1.0), "#4a8780", "sensor-rack"),
        ]
        for center, size, color, layer in boxes:
            cx, cy, cz = center
            sx, sy, sz = size
            vertices = [(cx+x*sx/2,cy+y*sy/2,cz+z*sz/2) for x,y,z in ((-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1))]
            for indices in ((0,1,2,3),(4,5,6,7),(0,4,7,3),(1,5,6,2),(3,2,6,7)):
                points = [coordinate for index in indices for coordinate in self.project(vertices[index], width, height)]
                canvas.create_polygon(*points, fill=color, outline="#8fb6ba", stipple="gray50" if layer == "mixing-volume" and self.state["view"] == "service" else "", tags=(layer,))
        for index, port in enumerate(self.fixture["ports"]):
            x, y = self.project((1.04 + (index % 2) * 0.18, 0.60 - (index // 2) * 0.26, 0.53), width, height)
            canvas.create_oval(x-6, y-6, x+6, y+6, fill=PALETTE["amber"], outline="", tags=("ports",))
            canvas.create_text(x, y, text=port["label"], fill=PALETTE["ground"], font=("TkDefaultFont", 7, "bold"), tags=("ports",))
        if "tracer-route" in selected["layers"]:
            segments = self.fixture["quality_tiers"][self.state["quality"]]["route_segments"]
            points = [coordinate for index in range(segments + 1) for coordinate in self.project((-1.25 + 2.45*index/segments, 0.03 + 0.26*math.sin(index*math.pi/segments), 0), width, height)]
            canvas.create_line(*points, fill="#ffd27c", width=4, smooth=False, tags=("tracer-route", f"segments-{segments}"))
        if "service-zone" in selected["layers"]:
            points = [coordinate for point in ((0.56,-0.48,0.55),(1.64,-0.48,0.55),(1.64,-0.48,1.19),(0.56,-0.48,1.19)) for coordinate in self.project(point, width, height)]
            canvas.create_polygon(*points, fill="#b95645", outline=PALETTE["coral"], dash=(8, 6), stipple="gray25", tags=("service-zone",))
            canvas.create_text(width / 2, height - 60, text="900 mm clear service zone", fill=PALETTE["coral"], font=("TkDefaultFont", 12, "bold"))
        canvas.create_text(22, height - 22, text=f"{self.state['quality']} / {self.fixture['quality_tiers'][self.state['quality']]['route_segments']} segments · fictional teaching geometry", fill=PALETTE["muted"], anchor="sw", font=("TkDefaultFont", 10))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--smoke", action="store_true", help="Construct actual native widgets, render, and close")
    args = parser.parse_args(argv)
    app = SceneController()
    if args.smoke:
        app.after(250, app.destroy)
    app.mainloop()


if __name__ == "__main__":
    main()
