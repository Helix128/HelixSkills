#!/usr/bin/env python3
"""Original deterministic model and HTML/SVG generator for the Calder C3 reference."""

from __future__ import annotations

import argparse
import copy
from html import escape
from html.parser import HTMLParser
import json
import math
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
VERSION = "1.0.0"
VIEW_IDS = ("overview", "flow", "service")
QUALITY_IDS = ("draft", "balanced", "detail")
LAYER_BY_VIEW = {
    "overview": ("shell", "inlet", "mixing-volume", "sensor-rack", "dimensions"),
    "flow": ("shell", "inlet", "mixing-volume", "sensor-rack", "tracer-route", "dimensions"),
    "service": ("shell-ghost", "inlet", "mixing-volume", "sensor-rack", "service-zone", "dimensions"),
}


class SceneContractError(ValueError):
    """The fixture, event stream or generated document violates the package contract."""


def canonical_json(value):
    return json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def load_fixture(path):
    with Path(path).open(encoding="utf-8") as stream:
        fixture = json.load(stream)
    validate_fixture(fixture)
    return fixture


def validate_fixture(fixture):
    if not isinstance(fixture, dict) or fixture.get("schema_version") != 1:
        raise SceneContractError("fixture schema_version must be 1")
    if fixture.get("fixture_id") != "calder-c3-air-corridor":
        raise SceneContractError("unknown scene fixture")
    views = fixture.get("views")
    if not isinstance(views, list) or [item.get("id") for item in views] != list(VIEW_IDS):
        raise SceneContractError("invalid scene: expected overview, flow and service in canonical order")
    for view in views:
        camera = view.get("camera", {})
        if not all(isinstance(camera.get(key), (int, float)) and not isinstance(camera.get(key), bool) for key in ("yaw", "pitch", "zoom")):
            raise SceneContractError(f"invalid scene camera for {view['id']}")
        if not math.isfinite(camera["yaw"]) or not math.isfinite(camera["pitch"]) or not math.isfinite(camera["zoom"]):
            raise SceneContractError(f"non-finite camera for {view['id']}")
        if not -55 <= camera["yaw"] <= 55 or not 5 <= camera["pitch"] <= 55 or not 0.7 <= camera["zoom"] <= 1.8:
            raise SceneContractError(f"camera outside inspection bounds for {view['id']}")
        if tuple(view.get("layers", ())) != LAYER_BY_VIEW[view["id"]]:
            raise SceneContractError(f"invalid scene layers for {view['id']}")
        for field in ("step", "label", "title", "body", "callout"):
            if not isinstance(view.get(field), str) or not view[field].strip():
                raise SceneContractError(f"missing explanatory content {view['id']}.{field}")
    if [item.get("id") for item in fixture.get("ports", [])] != [f"p{index}" for index in range(1, 7)]:
        raise SceneContractError("invalid scene: six ordered sensor ports are required")
    dimensions = fixture.get("dimensions", {})
    if dimensions != {"inlet_mm": 120, "mixing_mm": 480, "rack_offset_mm": 180, "service_clearance_mm": 900}:
        raise SceneContractError("invalid scene dimensions")
    tiers = fixture.get("quality_tiers", {})
    if tuple(tiers) != QUALITY_IDS:
        raise SceneContractError("quality tiers must be draft, balanced and detail")
    previous = 0
    for tier in QUALITY_IDS:
        settings = tiers[tier]
        if not isinstance(settings.get("route_segments"), int) or settings["route_segments"] <= previous:
            raise SceneContractError("quality tiers must increase route tessellation")
        previous = settings["route_segments"]
        if not 1 <= settings["pixel_ratio_cap"] <= 2:
            raise SceneContractError("pixel ratio cap outside 1..2")


def initial_state(fixture, view="overview", quality="balanced"):
    validate_fixture(fixture)
    if view not in VIEW_IDS:
        raise SceneContractError(f"unknown scene view: {view}")
    return apply_event(fixture, {"view": view, "quality": quality, "motion": "still"}, {"type": "reset"})


def apply_event(fixture, state, event):
    """Apply one normalized scene event; render backend/motion never enter semantic state."""
    validate_fixture(fixture)
    if not isinstance(state, dict) or not isinstance(event, dict) or not isinstance(event.get("type"), str):
        raise SceneContractError("state and typed event are required")
    kind = event["type"]
    result = copy.deepcopy(state)
    if kind == "reset":
        view = result.get("view", "overview")
        quality = result.get("quality", "balanced")
        if quality not in QUALITY_IDS:
            raise SceneContractError(f"invalid quality tier: {quality}")
        selected = next(item for item in fixture["views"] if item["id"] == view)
        return {
            "schema": "calder-scene-state/v1",
            "fixture_id": fixture["fixture_id"],
            "view": view,
            "quality": quality,
            "camera": {key: float(selected["camera"][key]) for key in ("yaw", "pitch", "zoom")},
            "revision": 0,
            "motion": result.get("motion", "still"),
            "renderer_request": result.get("renderer_request", "auto"),
        }
    if result.get("schema") != "calder-scene-state/v1" or result.get("fixture_id") != fixture["fixture_id"]:
        raise SceneContractError("invalid scene state header")
    if result.get("view") not in VIEW_IDS or result.get("quality") not in QUALITY_IDS:
        raise SceneContractError("invalid scene state view or quality")
    if kind == "select_view":
        view = event.get("view")
        if view not in VIEW_IDS:
            raise SceneContractError(f"unknown scene view: {view}")
        selected = next(item for item in fixture["views"] if item["id"] == view)
        result["view"] = view
        result["camera"] = {key: float(selected["camera"][key]) for key in ("yaw", "pitch", "zoom")}
    elif kind == "select_quality":
        quality = event.get("quality")
        if quality not in QUALITY_IDS:
            raise SceneContractError(f"invalid quality tier: {quality}")
        result["quality"] = quality
    elif kind == "orbit":
        delta = event.get("delta")
        if not isinstance(delta, dict) or set(delta) != {"yaw", "pitch"}:
            raise SceneContractError("orbit delta requires yaw and pitch")
        if any(not isinstance(delta[key], int) or isinstance(delta[key], bool) for key in ("yaw", "pitch")):
            raise SceneContractError("orbit delta must use deterministic integer degrees")
        result["camera"]["yaw"] = max(-55.0, min(55.0, result["camera"]["yaw"] + delta["yaw"]))
        result["camera"]["pitch"] = max(5.0, min(55.0, result["camera"]["pitch"] + delta["pitch"]))
    elif kind == "zoom":
        steps = event.get("steps")
        if not isinstance(steps, int) or isinstance(steps, bool) or abs(steps) > 4:
            raise SceneContractError("zoom steps must be an integer from -4 to 4")
        result["camera"]["zoom"] = round(max(0.7, min(1.8, result["camera"]["zoom"] + steps * 0.1)), 3)
    elif kind == "renderer_downshift":
        # Capability is deliberately absent from normalized semantic state.
        return result
    else:
        raise SceneContractError(f"unknown scene event: {kind}")
    result["revision"] = result["revision"] + 1
    return result


def run_trace(fixture, events, view="overview", quality="balanced"):
    state = initial_state(fixture, view, quality)
    trace = [{"event": {"type": "reset"}, "state": copy.deepcopy(state)}]
    for event in events:
        state = apply_event(fixture, state, event)
        trace.append({"event": copy.deepcopy(event), "state": copy.deepcopy(state)})
    return trace


def scene_inventory(fixture, variant="layered", events=None):
    if variant not in ("layered", "sequence"):
        raise SceneContractError(f"unknown structural variant: {variant}")
    trace = run_trace(fixture, events or [
        {"type": "select_view", "view": "flow"},
        {"type": "select_quality", "quality": "detail"},
        {"type": "orbit", "delta": {"yaw": 12, "pitch": -3}},
        {"type": "zoom", "steps": 1},
        {"type": "select_view", "view": "service"},
        {"type": "select_quality", "quality": "draft"},
    ])
    views = []
    for view in fixture["views"]:
        state = initial_state(fixture, view["id"])
        views.append({
            "id": view["id"], "step": view["step"], "label": view["label"],
            "title": view["title"], "body": view["body"], "callout": view["callout"],
            "state": state,
            "render_geometry": {
                "quality": state["quality"],
                "route_segments": fixture["quality_tiers"][state["quality"]]["route_segments"],
                "route_samples": [[round(index / fixture["quality_tiers"][state["quality"]]["route_segments"], 6), round(math.sin(index * math.pi / fixture["quality_tiers"][state["quality"]]["route_segments"]), 6)] for index in range(fixture["quality_tiers"][state["quality"]]["route_segments"] + 1)],
                "ports": [item["id"] for item in fixture["ports"]],
                "layers": list(view["layers"]),
            },
        })
    return {
        "schema": "calder-normalized-report/v1",
        "generator": "helix-immersive-progressive-core",
        "generator_version": VERSION,
        "variant": variant,
        "fixture_id": fixture["fixture_id"],
        "content": {
            "title": fixture["title"], "subtitle": fixture["subtitle"], "summary": fixture["summary"],
            "dimensions": fixture["dimensions"], "ports": fixture["ports"], "notes": fixture["notes"],
            "views": [{key: view[key] for key in ("id", "step", "label", "title", "body", "callout")} for view in fixture["views"]],
        },
        "views": views,
        "trace": trace,
        "structure": {
            "scene_count": 1 if variant == "layered" else 3,
            "control_count": 3 if variant == "layered" else 0,
            "composition": "one-layered-stage-with-live-view-controls" if variant == "layered" else "three-flat-explanatory-panels-in-source-order",
        },
        "capability_policy": {
            "html_text_without_script": True,
            "initial_poster": "inline-svg",
            "reduced_motion_before_first_frame": True,
            "renderer_values_in_normalized_state": [],
            "allowed_renderers": ["webgl2", "canvas2d", "inline-svg"],
        },
    }


def poster_svg(fixture, view_id, reduced=False):
    view = next(item for item in fixture["views"] if item["id"] == view_id)
    ghost = view_id == "service"
    shell_opacity = "0.16" if ghost else "0.46"
    route = ""
    if view_id == "flow":
        route = '<path d="M125 252 C225 190 310 310 420 234 S570 192 625 225" fill="none" stroke="#f3bd62" stroke-width="8" stroke-linecap="round"/><path d="M625 225 L635 145 M625 225 L655 145 M625 225 L675 145 M625 225 L695 145 M625 225 L715 145 M625 225 L735 145" fill="none" stroke="#f3bd62" stroke-width="3"/>'
    service = ''
    if view_id == "service":
        service = '<path d="M490 326 H705 V394 H490 Z" fill="#e88667" fill-opacity=".18" stroke="#e88667" stroke-width="2" stroke-dasharray="9 7"/><text x="597" y="420" class="dimension" text-anchor="middle">900 mm clear service zone</text>'
    opacity = "0.38" if view_id == "flow" else "1"
    return f'''<svg viewBox="0 0 800 480" role="img" aria-labelledby="poster-title-{view_id} poster-desc-{view_id}" data-view="{view_id}" data-renderer="inline-svg">
<title id="poster-title-{view_id}">{escape(view['title'])}</title>
<desc id="poster-desc-{view_id}">{escape(view['body'])}</desc>
<rect width="800" height="480" fill="#0b2029"/>
<g fill="none" stroke="#31505a" stroke-width="1" opacity=".65"><path d="M0 440H800 M80 0V480 M240 0V480 M400 0V480 M560 0V480 M720 0V480"/></g>
<text x="48" y="58" class="eyebrow">CALDER C3 / {view['step']}</text>
<text x="48" y="95" class="poster-heading">{escape(view['title'])}</text>
<g stroke-linejoin="round">
<path d="M180 186 L510 132 L700 198 L370 262 Z" fill="#163844" fill-opacity="{shell_opacity}" stroke="#7ca5ad"/>
<path d="M180 186 V315 L370 390 V262 M370 390 L700 318 V198 M510 132 V256" fill="#163844" fill-opacity="{shell_opacity}" stroke="#7ca5ad"/>
<path d="M95 230 L177 205 L250 234 L168 261 Z M95 230 V278 L168 310 V261 M168 310 L250 282 V234" fill="#244f59" stroke="#9fc0c5"/>
<text x="112" y="340" class="label">120 mm inlet</text>
<path d="M278 210 L470 171 L570 213 L378 258 Z M278 210 V297 L378 347 V258 M378 347 L570 300 V213" fill="#24505b" fill-opacity="{opacity}" stroke="#a1c3c6"/>
<text x="329" y="375" class="label">480 mm mix</text>
<g stroke="#b9d5d6" fill="#d7e7dc">{''.join(f'<path d="M{605 + i * 22} 195 L{585 + i * 22} 248" stroke="#89afb3"/><circle cx="{605 + i * 22}" cy="184" r="10"/><text x="{605 + i * 22}" y="188" class="port" text-anchor="middle">P{i + 1}</text>' for i in range(6))}</g>
{route}{service}
<path d="M512 296 L583 275" class="dimension-line"/><text x="546" y="322" class="dimension" text-anchor="middle">180 mm offset</text>
</g>
<text x="48" y="455" class="callout">{escape(view['callout'])}</text>
<style>
text{{font-family:system-ui,sans-serif;fill:#d7e7dc}}.eyebrow{{font-size:15px;letter-spacing:2px;fill:#88b6bd}}.poster-heading{{font-size:22px;font-weight:650}}.label{{font-size:17px}}.port{{font-size:10px;fill:#0b2029;font-weight:700}}.dimension{{font-size:15px;fill:#e2ab9d}}.dimension-line{{stroke:#e2ab9d;stroke-width:2}}.callout{{font-size:18px;fill:#f3bd62;font-weight:650}}
</style></svg>'''


def render_html(fixture, variant):
    inventory = scene_inventory(fixture, variant)
    style = (Path(__file__).resolve().parent / "style.css").read_text(encoding="utf-8")
    browser = ""
    stage = ""
    cards = []
    for view in fixture["views"]:
        poster = poster_svg(fixture, view["id"]).replace(f"poster-title-{view['id']}", f"poster-title-card-{view['id']}").replace(f"poster-desc-{view['id']}", f"poster-desc-card-{view['id']}")
        if variant == "layered":
            cards.append(f'''<li><article data-content-id="view-{view['id']}" data-view="{view['id']}" aria-labelledby="title-{view['id']}">
<p class="step">{view['step']} / {escape(view['label'])}</p><h3 id="title-{view['id']}">{escape(view['title'])}</h3>
<p>{escape(view['body'])}</p><p class="callout">{escape(view['callout'])}</p></article></li>''')
        else:
            cards.append(f'''<li class="sequence-step"><article data-content-id="view-{view['id']}" data-view="{view['id']}" aria-labelledby="title-{view['id']}">
<div class="sequence-poster" id="poster-{view['id']}" tabindex="-1">{poster}</div><div class="sequence-copy"><p class="step">{view['step']} / {escape(view['label'])}</p><h3 id="title-{view['id']}">{escape(view['title'])}</h3>
<p>{escape(view['body'])}</p><p class="callout">{escape(view['callout'])}</p></div></article></li>''')
    if variant == "layered":
        buttons = ''.join(f'<button type="button" data-view-control="{view["id"]}" aria-pressed="{str(view["id"] == "overview").lower()}" aria-controls="view-{view["id"]}" data-content-id="control-{view["id"]}"><span>{view["step"]}</span>{escape(view["label"])}</button>' for view in fixture["views"])
        stage_posters = ''.join(poster_svg(fixture, view["id"]).replace(f'poster-title-{view["id"]}', f'poster-title-stage-{view["id"]}').replace(f'poster-desc-{view["id"]}', f'poster-desc-stage-{view["id"]}').replace('role="img"', 'role="img"' + ('' if view["id"] == 'overview' else ' hidden'), 1) for view in fixture["views"])
        stage = f'''<section class="stage" aria-label="Interactive layered scene"><div class="stage-toolbar"><p id="render-status" role="status" data-renderer-state="poster">Inline SVG poster / reading ready</p><div class="view-controls" aria-label="Scene view">{buttons}</div></div>
<div id="scene" class="scene" data-active-view="overview">{stage_posters}<canvas id="scene-canvas" width="800" height="480" hidden aria-hidden="true"></canvas></div>
<p id="scene-announcement" class="visually-hidden" aria-live="polite"></p><noscript><p class="fallback-note">JavaScript is off. The SVG poster and all three explanations remain readable below.</p></noscript></section>'''
        fixture_script = '<script id="calder-fixture" type="application/json">' + json.dumps(fixture, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + '</script>'
        browser = fixture_script + '<script src="scene-core.js"></script><script src="browser.js"></script>'
    return f'''<!doctype html>
<html lang="en" data-variant="{variant}" data-motion="still">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="color-scheme" content="dark"><title>{escape(fixture['title'])} — spatial explanation</title><style>{style}</style></head>
<body>
<a class="skip-link" href="#explanation">Skip scene to the complete explanation</a>
<header><p class="eyebrow">FIELD NOTE 07 / ORIGINAL TEACHING MODEL</p><h1>{escape(fixture['title'])}</h1><p class="subtitle">{escape(fixture['subtitle'])}</p><p class="summary">{escape(fixture['summary'])}</p></header>
<main id="explanation" tabindex="-1">
<p class="disclosure">Fictional dimensions and geometry. The tracer route explains alignment; it is not a fluid simulation or an engineering specification.</p>
{stage}
<ol class="{'view-cards' if variant == 'layered' else 'flat-sequence'}" aria-label="Three spatial explanations">{''.join(cards)}</ol>
<section class="dimensions" aria-labelledby="dimensions-title"><h2 id="dimensions-title">Fixed setup facts</h2><dl><div><dt>Inlet</dt><dd>120 mm</dd></div><div><dt>Mixing volume</dt><dd>480 mm</dd></div><div><dt>Rack offset</dt><dd>180 mm</dd></div><div><dt>Service clearance</dt><dd>900 mm</dd></div></dl><p>Six ports remain P1 through P6 in every view and both structures.</p></section>
<footer>{''.join(f'<p>{escape(note)}</p>' for note in fixture['notes'])}</footer>
</main>{browser}</body></html>'''


class ContentParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.records = []
        self.current = None
        self.in_main = False
        self.canvas_hidden = False
        self.remote_tokens = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "main":
            self.in_main = True
        if tag == "article" and values.get("data-content-id", "").startswith("view-"):
            self.current = {"id": values["data-content-id"], "view": values.get("data-view"), "text": []}
            self.records.append(self.current)
        if tag == "canvas" and values.get("id") == "scene-canvas":
            self.canvas_hidden = "hidden" in values and values.get("aria-hidden") == "true"
        for key in ("src", "href"):
            value = values.get(key, "")
            if re.match(r"^[a-z]+:", value) and not value.startswith("#"):
                self.remote_tokens.append(value)

    def handle_endtag(self, tag):
        if tag == "article":
            self.current = None
        if tag == "main":
            self.in_main = False

    def handle_data(self, data):
        if self.current is not None and data.strip():
            self.current["text"].append(" ".join(data.split()))


def inspect_html(html_text, fixture, variant):
    parser = ContentParser()
    parser.feed(html_text)
    expected_ids = [f"view-{view}" for view in VIEW_IDS]
    if [item["id"] for item in parser.records] != expected_ids:
        raise SceneContractError("DOM explanatory source order differs from canonical fixture")
    for record, view in zip(parser.records, fixture["views"]):
        for value in (view["label"], view["title"], view["body"], view["callout"]):
            if value not in " ".join(record["text"]):
                raise SceneContractError(f"DOM text differs from canonical fixture for {view['id']}")
    if parser.remote_tokens:
        raise SceneContractError("remote document asset or navigation is forbidden")
    if 'href="#explanation"' not in html_text or 'id="explanation" tabindex="-1"' not in html_text:
        raise SceneContractError("reading-first skip route is missing")
    embedded = re.search(r'<script id="calder-fixture" type="application/json">(.*?)</script>', html_text, re.DOTALL)
    if variant == "layered":
        if not embedded or json.loads(embedded.group(1)) != fixture:
            raise SceneContractError("embedded browser fixture differs from canonical fixture")
    elif embedded:
        raise SceneContractError("flat alternative must not need the browser fixture")
    duplicate_ids = re.findall(r'\bid="([^"]+)"', html_text)
    if len(duplicate_ids) != len(set(duplicate_ids)):
        raise SceneContractError("duplicate DOM or inline SVG IDs")
    if variant == "layered":
        if not parser.canvas_hidden or html_text.count('data-view-control="') != 3:
            raise SceneContractError("layered variant needs a hidden optional canvas and three real controls")
        if 'src="scene-core.js"' not in html_text or 'src="browser.js"' not in html_text:
            raise SceneContractError("layered enhancement modules are missing")
        if "position:sticky" not in html_text:
            raise SceneContractError("layered scene must keep spatial context alongside explanatory copy")
    else:
        if html_text.count('class="sequence-poster"') != 3 or 'class="stage"' in html_text or "<canvas" in html_text:
            raise SceneContractError("flat alternative must use three independent explanatory panels, not a layered skin")
    compact_html = re.sub(r"\s+", "", html_text)
    if "@media(prefers-reduced-motion:reduce)" not in compact_html or "scroll-behavior" in compact_html:
        raise SceneContractError("reduced motion must be static and ordinary scroll must remain untouched")
    return {"content_ids": expected_ids, "variant": variant, "remote_assets": 0}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, default=Path(__file__).resolve().with_name("fixture.json"))
    parser.add_argument("--variant", choices=("layered", "sequence"), default="layered")
    parser.add_argument("--report", action="store_true")
    parser.add_argument("--reduced-svg", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    fixture = load_fixture(args.fixture)
    if args.reduced_svg:
        # Reduced evidence always uses the flow state, with no animation or dependency.
        output = poster_svg(fixture, "flow", reduced=True)
    elif args.report:
        output = canonical_json(scene_inventory(fixture, args.variant))
    else:
        output = render_html(fixture, args.variant)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(output, encoding="utf-8")


if __name__ == "__main__":
    main()
