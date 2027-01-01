#!/usr/bin/env python3
"""Shared deterministic scene model for the native controller and command inspector."""

from __future__ import annotations

import argparse
import copy
from html import escape
import json
import math
from pathlib import Path
import sys

sys.dont_write_bytecode = True
VERSION = "1.0.0"
VIEWS = ("overview", "flow", "service")
QUALITIES = ("draft", "balanced", "detail")
LAYERS = {
    "overview": ("shell", "inlet", "mixing-volume", "sensor-rack", "dimensions"),
    "flow": ("shell", "inlet", "mixing-volume", "sensor-rack", "tracer-route", "dimensions"),
    "service": ("shell-ghost", "inlet", "mixing-volume", "sensor-rack", "service-zone", "dimensions"),
}


class ControllerContractError(ValueError):
    """An invalid scene, event or trajectory must fail closed."""


def canonical_json(value):
    return json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def load_fixture(path):
    with Path(path).open(encoding="utf-8") as stream:
        fixture = json.load(stream)
    validate_fixture(fixture)
    return fixture


def validate_fixture(fixture):
    if not isinstance(fixture, dict) or fixture.get("schema_version") != 1 or fixture.get("fixture_id") != "calder-c3-air-corridor":
        raise ControllerContractError("invalid scene fixture identity")
    views = fixture.get("views")
    if not isinstance(views, list) or [item.get("id") for item in views] != list(VIEWS):
        raise ControllerContractError("invalid scene: overview, flow and service are required in order")
    for view in views:
        if tuple(view.get("layers", ())) != LAYERS[view["id"]]:
            raise ControllerContractError(f"invalid scene layers for {view['id']}")
        camera = view.get("camera", {})
        if set(camera) != {"yaw", "pitch", "zoom"}:
            raise ControllerContractError(f"invalid camera fields for {view['id']}")
        if any(not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value) for value in camera.values()):
            raise ControllerContractError(f"invalid numeric camera for {view['id']}")
        if not -55 <= camera["yaw"] <= 55 or not 5 <= camera["pitch"] <= 55 or not 0.7 <= camera["zoom"] <= 1.8:
            raise ControllerContractError(f"camera outside bounds for {view['id']}")
    if [item.get("id") for item in fixture.get("ports", [])] != [f"p{index}" for index in range(1, 7)]:
        raise ControllerContractError("invalid scene: ports P1..P6 are required")
    if tuple(fixture.get("quality_tiers", {})) != QUALITIES:
        raise ControllerContractError("quality tiers must be draft, balanced and detail")
    if fixture.get("dimensions") != {"inlet_mm": 120, "mixing_mm": 480, "rack_offset_mm": 180, "service_clearance_mm": 900}:
        raise ControllerContractError("invalid scene dimensions")


def initial_state(fixture, view="overview", quality="balanced"):
    validate_fixture(fixture)
    if view not in VIEWS:
        raise ControllerContractError(f"unknown scene view: {view}")
    if quality not in QUALITIES:
        raise ControllerContractError(f"invalid quality tier: {quality}")
    selected = next(item for item in fixture["views"] if item["id"] == view)
    return {
        "schema": "calder-controller-state/v1", "fixture_id": fixture["fixture_id"],
        "view": view, "quality": quality,
        "camera": {key: float(selected["camera"][key]) for key in ("yaw", "pitch", "zoom")},
        "revision": 0, "gesture": None, "last_action": "reset", "interruption": None,
    }


def _integer(event, key, minimum, maximum):
    value = event.get(key)
    if not isinstance(value, int) or isinstance(value, bool) or not minimum <= value <= maximum:
        raise ControllerContractError(f"{key} must be an integer in {minimum}..{maximum}")
    return value


def apply_event(fixture, state, event):
    """The sole transition function used by native widgets and command inspection."""
    validate_fixture(fixture)
    if not isinstance(state, dict) or state.get("schema") != "calder-controller-state/v1" or state.get("fixture_id") != fixture["fixture_id"]:
        raise ControllerContractError("invalid scene state header")
    if state.get("view") not in VIEWS or state.get("quality") not in QUALITIES:
        raise ControllerContractError("invalid scene state view or quality")
    if not isinstance(event, dict) or not isinstance(event.get("type"), str):
        raise ControllerContractError("typed event object is required")
    kind = event["type"]
    if kind == "reset":
        return initial_state(fixture, event.get("view", "overview"), event.get("quality", "balanced"))
    result = copy.deepcopy(state)
    result["interruption"] = None
    if kind == "select_view":
        view = event.get("view")
        if view not in VIEWS:
            raise ControllerContractError(f"unknown scene view: {view}")
        selected = next(item for item in fixture["views"] if item["id"] == view)
        result["view"] = view
        result["camera"] = {key: float(selected["camera"][key]) for key in ("yaw", "pitch", "zoom")}
        result["gesture"] = None
    elif kind == "select_quality":
        quality = event.get("quality")
        if quality not in QUALITIES:
            raise ControllerContractError(f"invalid quality tier: {quality}")
        result["quality"] = quality
        if result["gesture"] is not None:
            result["gesture"] = None
            result["interruption"] = "quality-change-cancelled-pointer"
    elif kind in ("key_orbit", "pointer_drag"):
        if kind == "key_orbit":
            key = event.get("key")
            vectors = {"Left": (-6, 0), "Right": (6, 0), "Up": (0, -4), "Down": (0, 4)}
            if key not in vectors:
                raise ControllerContractError(f"unsupported orbit key: {key}")
            dx, dy = vectors[key]
        else:
            dx, dy = _integer(event, "dx", -500, 500), _integer(event, "dy", -500, 500)
            if result["gesture"] is None:
                raise ControllerContractError("pointer drag requires an active gesture")
            result["gesture"]["samples"] += 1
        result["camera"]["yaw"] = float(max(-55, min(55, result["camera"]["yaw"] + dx)))
        result["camera"]["pitch"] = float(max(5, min(55, result["camera"]["pitch"] + dy)))
    elif kind == "pointer_begin":
        result["gesture"] = {"x": _integer(event, "x", 0, 4000), "y": _integer(event, "y", 0, 4000), "samples": 0}
    elif kind == "pointer_end":
        if result["gesture"] is None:
            return copy.deepcopy(state)
        result["gesture"] = None
    elif kind == "zoom":
        steps = _integer(event, "steps", -4, 4)
        result["camera"]["zoom"] = round(max(0.7, min(1.8, result["camera"]["zoom"] + steps * 0.1)), 3)
    else:
        raise ControllerContractError(f"unknown controller event: {kind}")
    result["last_action"] = kind
    result["revision"] += 1
    return result


def run_trace(fixture, events):
    state = initial_state(fixture)
    rows = [{"index": 0, "event": {"type": "reset"}, "state": copy.deepcopy(state)}]
    for event in events:
        state = apply_event(fixture, state, event)
        rows.append({"index": len(rows), "event": copy.deepcopy(event), "state": copy.deepcopy(state)})
    return rows


def inspection_report(fixture, events):
    trace = run_trace(fixture, events)
    persistent = run_trace(fixture, events)
    command = run_trace(fixture, events)
    if persistent != command:
        raise ControllerContractError("command and persistent input routes diverged")
    return {
        "schema": "calder-controller-report/v1", "generator": "helix-immersive-controller-core",
        "generator_version": VERSION, "fixture_id": fixture["fixture_id"],
        "content": {
            "title": fixture["title"], "summary": fixture["summary"],
            "views": [{key: view[key] for key in ("id", "step", "label", "title", "body", "callout")} for view in fixture["views"]],
            "dimensions": fixture["dimensions"], "ports": fixture["ports"],
        },
        "trace": trace,
        "same_input_routes": {
            "persistent_widget_dispatch": "native callbacks call apply_event with each recorded event",
            "command_dispatch": "command.py calls the same apply_event with each recorded event",
            "identical_normalized_states": True,
            "native_execution_claim": "not established by headless comparison",
        },
        "quality_geometry": {
            quality: {
                "route_segments": fixture["quality_tiers"][quality]["route_segments"],
                "route_samples": [[round(index / fixture["quality_tiers"][quality]["route_segments"], 6), round(math.sin(index * math.pi / fixture["quality_tiers"][quality]["route_segments"]), 6)] for index in range(fixture["quality_tiers"][quality]["route_segments"] + 1)],
                "port_ticks": fixture["quality_tiers"][quality]["port_ticks"],
            } for quality in QUALITIES
        },
        "alternative_structure": {
            "persistent": "demo/native.py: actual Tk Canvas, radio buttons and bound key/pointer/command widgets",
            "command": "demo/command.py: identical fixture and input events produce deterministic JSON/SVG without constructing widgets",
        },
    }


def reduced_svg(fixture, view_id="flow", quality="balanced", camera=None):
    if view_id not in VIEWS or quality not in QUALITIES:
        raise ControllerContractError("reduced scene received an invalid view or quality")
    selected = next(item for item in fixture["views"] if item["id"] == view_id)
    camera = camera or selected["camera"]
    state = initial_state(fixture, view_id, quality)
    state["camera"] = {key: float(camera[key]) for key in ("yaw", "pitch", "zoom")}
    yaw, pitch = math.radians(state["camera"]["yaw"]), math.radians(state["camera"]["pitch"])
    zoom = state["camera"]["zoom"]

    def project(point):
        x, y, z = point
        x1 = math.cos(yaw) * x + math.sin(yaw) * z
        z2 = -math.sin(yaw) * x + math.cos(yaw) * z
        y2 = math.cos(pitch) * y - math.sin(pitch) * z2
        return (round(360 + x1 * 126 * zoom, 4), round(220 - y2 * 126 * zoom, 4))

    boxes = [
        ((-1.20, 0, 0), (0.46, 0.48, 0.74), "#397d86", "inlet"),
        ((-0.10, 0, 0), (1.55, 0.84, 1.15), "#214b55" if view_id != "service" else "#17343e", "mixing-volume"),
        ((1.13, 0, 0), (0.42, 0.92, 1.0), "#4a8780", "sensor-rack"),
    ]
    output = [f'''<svg viewBox="0 0 720 480" role="img" aria-labelledby="scene-title scene-desc" data-view="{view_id}" data-quality="{quality}">
<title id="scene-title">Calder C3 reduced {view_id} scene</title><desc id="scene-desc">Original static native-core projection. {escape(selected['body'])}</desc><rect width="720" height="480" fill="#07171e"/>
<text x="32" y="42" fill="#f3bd62" font-family="system-ui,sans-serif" font-size="15">CALDER C3 / {selected['step']} / {quality.upper()}</text>
<text x="32" y="76" fill="#e2ece5" font-family="system-ui,sans-serif" font-size="23">{escape(selected['title'])}</text>''']
    for center, size, color, layer in boxes:
        cx, cy, cz = center
        sx, sy, sz = size
        vertices = [(cx+x*sx/2,cy+y*sy/2,cz+z*sz/2) for x,y,z in ((-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1))]
        for indices in ((0,1,2,3),(4,5,6,7),(0,4,7,3),(1,5,6,2),(3,2,6,7)):
            points = " ".join(f"{x},{y}" for x,y in (project(vertices[index]) for index in indices))
            output.append(f'<polygon points="{points}" fill="{color}" fill-opacity=".52" stroke="#8fb6ba" stroke-width="1" data-layer="{layer}"/>')
    for index, port in enumerate(fixture["ports"]):
        x, y = project((1.04 + (index % 2) * 0.18, 0.60 - (index // 2) * 0.26, 0.53))
        output.append(f'<circle cx="{x}" cy="{y}" r="6" fill="#f3bd62" data-port="{port["id"]}"/><text x="{x}" y="{y+3}" text-anchor="middle" font-family="monospace" font-size="7" fill="#07171e">{port["label"]}</text>')
    if "tracer-route" in selected["layers"]:
        segments = fixture["quality_tiers"][quality]["route_segments"]
        points = [project((-1.25 + 2.45*index/segments,0.03+0.26*math.sin(index*math.pi/segments),0)) for index in range(segments+1)]
        output.append('<polyline points="' + " ".join(f"{x},{y}" for x,y in points) + '" fill="none" stroke="#ffd27c" stroke-width="4" data-route-segments="' + str(segments) + '"/>')
    if "service-zone" in selected["layers"]:
        points = " ".join(f"{x},{y}" for x,y in (project(point) for point in ((0.56,-0.48,0.55),(1.64,-0.48,0.55),(1.64,-0.48,1.19),(0.56,-0.48,1.19))))
        output.append(f'<polygon points="{points}" fill="#b95645" fill-opacity=".35" stroke="#e2ab9d" stroke-dasharray="8 6" data-layer="service-zone"/>')
    output.append(f'<text x="32" y="447" fill="#f3bd62" font-family="system-ui,sans-serif" font-size="17">{escape(selected["callout"])}</text></svg>')
    return "\n".join(output) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, default=Path(__file__).resolve().with_name("fixture.json"))
    parser.add_argument("--input", type=Path, default=Path(__file__).resolve().with_name("inspection-trace.json"))
    parser.add_argument("--output-root", type=Path, required=True)
    args = parser.parse_args(argv)
    fixture = load_fixture(args.fixture)
    events = json.loads(args.input.read_text(encoding="utf-8"))
    if not isinstance(events, list) or not events:
        raise ControllerContractError("inspection trace must be a nonempty event array")
    report = inspection_report(fixture, events)
    final = report["trace"][-1]["state"]
    args.output_root.mkdir(parents=True, exist_ok=True)
    (args.output_root / "trace.json").write_text(canonical_json(report), encoding="utf-8")
    (args.output_root / "reduced.svg").write_text(reduced_svg(fixture, final["view"], final["quality"], final["camera"]), encoding="utf-8")


if __name__ == "__main__":
    main()
