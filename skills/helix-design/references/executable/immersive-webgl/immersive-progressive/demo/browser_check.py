#!/usr/bin/env python3
"""Actual Chromium WebGL/Canvas/DOM verification and original local captures."""

import argparse
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
from browser_driver import BrowserSession

EXPECTED_HASH_FILES = ("index.html", "sequence.html", "style.css", "browser.js", "scene-core.js", "fixture.json")


def digest_bytes(value):
    return hashlib.sha256(value).hexdigest()


def digest_file(path):
    return digest_bytes(Path(path).read_bytes())


def wait_until(browser, script, message, attempts=100):
    for _ in range(attempts):
        if browser.execute(script):
            return
        time.sleep(0.04)
    raise AssertionError(message)


def canvas_readback(browser):
    encoded = browser.execute("""
      const canvas=document.getElementById('scene-canvas');
      const gl=canvas.getContext('webgl2');
      if(!gl)return {error:'active canvas has no WebGL2 context'};
      const pixels=new Uint8Array(canvas.width*canvas.height*4);
      gl.finish();gl.readPixels(0,0,canvas.width,canvas.height,gl.RGBA,gl.UNSIGNED_BYTE,pixels);
      const colors=new Set();let nonBackground=0;let luminance=0;
      for(let index=0;index<pixels.length;index+=64){
        const r=pixels[index],g=pixels[index+1],b=pixels[index+2];
        if(r!==7||g!==19||b!==25)nonBackground+=1;
        luminance+=r+g+b;colors.add((r<<16)|(g<<8)|b);
      }
      return {png:canvas.toDataURL('image/png'),width:canvas.width,height:canvas.height,sampled_pixels:Math.ceil(pixels.length/64),sampled_non_background:nonBackground,sampled_unique_colors:colors.size,sampled_rgb_sum:luminance,gl_error:gl.getError()};
    """)
    if "error" in encoded:
        raise AssertionError(encoded["error"])
    if encoded["gl_error"] != 0 or encoded["sampled_non_background"] < 200 or encoded["sampled_unique_colors"] < 4:
        raise AssertionError(f"WebGL readback lacks meaningful scene pixels: {encoded}")
    import base64
    png = base64.b64decode(encoded.pop("png").split(",", 1)[1])
    encoded["png_sha256"] = digest_bytes(png)
    return encoded, png


def dom_inventory(browser, label):
    value = browser.execute(r"""
      const label=arguments[0];
      const visible=(element)=>{const style=getComputedStyle(element);const rect=element.getBoundingClientRect();const focusableSkip=!element.classList.contains('skip-link')||document.activeElement===element;return style.display!=='none'&&style.visibility!=='hidden'&&rect.width>1&&rect.height>1&&rect.bottom>0&&rect.top<innerHeight&&rect.right>0&&rect.left<innerWidth&&focusableSkip&&!element.classList.contains('visually-hidden');};
      const elements=[...document.querySelectorAll('h1,h2,h3,p,a,button,dt,dd')].filter(visible);
      const boxes=elements.map((element)=>{const r=element.getBoundingClientRect();return {tag:element.tagName,id:element.id||element.dataset.viewControl||element.dataset.contentId||element.textContent.trim().slice(0,48),left:r.left,top:r.top,right:r.right,bottom:r.bottom,width:r.width,height:r.height,font_px:parseFloat(getComputedStyle(element).fontSize),element};});
      const overlaps=[];
      for(let first=0;first<boxes.length;first++)for(let second=first+1;second<boxes.length;second++){
        const a=boxes[first],b=boxes[second];
        if(a.element.contains(b.element)||b.element.contains(a.element))continue;
        const width=Math.min(a.right,b.right)-Math.max(a.left,b.left),height=Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top);
        if(width>1&&height>1)overlaps.push({first:a.id,second:b.id,width,height});
      }
      boxes.forEach((box)=>delete box.element);
      const canonical=[...document.querySelectorAll('article[data-content-id^="view-"]')].map((article)=>{const copy=article.querySelector('.sequence-copy')||article;return {id:article.dataset.contentId,text:copy.innerText.replace(/\s+/g,' ').trim()};});
      return {label,viewport:[innerWidth,innerHeight],page_width:document.documentElement.scrollWidth,body_width:document.body.scrollWidth,overlap_count:overlaps.length,overlaps,canonical,minimum_text_px:Math.min(...boxes.map((box)=>box.font_px)),canvas_hidden:document.getElementById('scene-canvas')?.hidden??null,render_status:document.getElementById('render-status')?.textContent??null,motion:document.documentElement.dataset.motion,renderer:document.documentElement.dataset.renderer||'inline-svg',resource_schemes:performance.getEntriesByType('resource').map((entry)=>new URL(entry.name).protocol)};
    """, label)
    if value["page_width"] > value["viewport"][0] or value["body_width"] > value["viewport"][0]:
        raise AssertionError(f"horizontal overflow at {label}: {value}")
    if value["overlap_count"]:
        raise AssertionError(f"text overlap at {label}: {value['overlaps']}")
    if any(scheme not in ("file:", "data:", "blob:") for scheme in value["resource_schemes"]):
        raise AssertionError(f"non-local renderer resource at {label}: {value['resource_schemes']}")
    if value["minimum_text_px"] < 11.9:
        raise AssertionError(f"unexpected tiny HTML text at {label}: {value}")
    value.pop("overlaps")
    return value


def assert_frame_current(report, context):
    frame = report["last_frame"]
    if frame is None:
        raise AssertionError(f"{context}: a valid renderer did not emit a frame")
    for key in ("view", "quality", "revision"):
        if frame[key] != report["state"][key]:
            raise AssertionError(f"{context}: frame/state {key} mismatch: {frame} / {report['state']}")
    if frame["camera"] != report["state"]["camera"] or frame["renderer"] != report["backend"]["kind"]:
        raise AssertionError(f"{context}: stale camera or renderer: {frame}")
    if report["backend"]["kind"] == "webgl2" and report["state"]["view"] == "flow":
        fixture = json.loads((HERE / "fixture.json").read_text(encoding="utf-8"))
        expected = 360 + 36 * fixture["quality_tiers"][report["state"]["quality"]]["route_segments"]
        if frame["primitive_vertices"] != expected:
            raise AssertionError(f"{context}: geometry does not match normalized quality: {frame} != {expected}")


def assert_expected_state(report, view, quality, revision, context, allow_pending=False):
    actual = report["state"]
    if (actual["view"], actual["quality"], actual["revision"]) != (view, quality, revision):
        raise AssertionError(f"{context}: {(view, quality, revision)} expected; got {actual}")
    assert_frame_current(report, context)
    if report["pending_view"] is not None and not allow_pending:
        raise AssertionError(f"{context}: completion left a pending view token")


def assert_no_uncaught(browser, context):
    entries = browser.logs()
    severe = [entry for entry in entries if entry.get("level") == "SEVERE"]
    if severe:
        raise AssertionError(f"{context}: uncaught browser errors: {severe}")
    return severe


def run_qa_regressions(output_root):
    output_root = Path(output_root)
    output_root.mkdir(parents=True, exist_ok=True)
    result = {"state": "pass", "evidence_version": "1.1.0"}
    browser = BrowserSession()
    captures = []
    try:
        browser.open(HERE / "index.html")
        same_tick = browser.execute_async("""
          const done=arguments[arguments.length-1];
          const transition=window.CalderDemo.setView('flow');
          window.CalderDemo.selectQuality('detail');
          const during=window.CalderDemo.getReport();
          transition.then((completion)=>done({during,completion,settled:window.CalderDemo.getReport()}));
        """)
        assert_expected_state(same_tick["during"], "overview", "detail", 1, "quality before pending view settles", allow_pending=True)
        assert_expected_state(same_tick["settled"], "flow", "detail", 2, "same-tick view and quality rebased on completion")
        result["same_tick"] = same_tick
        rapid = browser.execute_async("""
          const done=arguments[arguments.length-1];
          const first=window.CalderDemo.setView('service');
          const second=window.CalderDemo.setView('overview');
          const third=window.CalderDemo.setView('service');
          Promise.all([first,second,third]).then((transitions)=>done({transitions,report:window.CalderDemo.getReport()}));
        """)
        if [item["committed"] for item in rapid["transitions"]] != [False, False, True]:
            raise AssertionError(f"rapid transitions did not resolve superseded Promises explicitly: {rapid}")
        assert_expected_state(rapid["report"], "service", "detail", 3, "rapid repeat latest view wins")
        result["rapid_repeats"] = rapid
        browser.execute("document.querySelector('[data-view-control=overview]').click();document.querySelector('[data-view-control=flow]').click();return true;")
        wait_until(browser, "return window.CalderDemo.getState().revision===4 && window.CalderDemo.getReport().pending_view===null", "pointer selections left stale pending state", attempts=120)
        pointer = browser.execute("return {report:window.CalderDemo.getReport(),pressed:[...document.querySelectorAll('[data-view-control]')].filter(x=>x.getAttribute('aria-pressed')==='true').map(x=>x.dataset.viewControl),poster:[...document.querySelectorAll('#scene svg[data-view]')].filter(x=>!x.hasAttribute('hidden')).map(x=>x.dataset.view)}")
        if pointer["pressed"] != ["flow"] or pointer["poster"] != ["flow"]:
            raise AssertionError(f"pointer controls/poster are stale: {pointer}")
        assert_expected_state(pointer["report"], "flow", "detail", 4, "pointer latest view wins")
        result["pointer_selection"] = pointer
        before_after = browser.execute_async("""
          const done=arguments[arguments.length-1];
          const pending=window.CalderDemo.setView('overview');
          window.CalderDemo.selectQuality('draft');
          const before=window.CalderDemo.getReport();
          pending.then((completion)=>{
            const committed=window.CalderDemo.getReport();
            window.CalderDemo.selectQuality('balanced');
            done({before,committed,after:window.CalderDemo.getReport()});
          });
        """)
        assert_expected_state(before_after["before"], "flow", "draft", 5, "quality update before view completion", allow_pending=True)
        assert_expected_state(before_after["committed"], "overview", "draft", 6, "view completion rebased after quality update")
        assert_expected_state(before_after["after"], "overview", "balanced", 7, "quality update after view completion")
        result["quality_before_after_settle"] = before_after
        browser.execute("document.getElementById('scene').scrollIntoView({block:'center'});return true;")
        browser.screenshot(output_root / "qa-quality-sequence.png")
        captures.append("qa-quality-sequence.png")
        assert_no_uncaught(browser, "quality transition regressions")
    finally:
        browser.close()

    failure_source = """
      window.allowCanvas2d=false;
      const originalContext=HTMLCanvasElement.prototype.getContext;
      HTMLCanvasElement.prototype.getContext=function(type,...args){
        if(type==='2d'&&!window.allowCanvas2d)return null;
        return originalContext.call(this,type,...args);
      };
      const originalShader=WebGL2RenderingContext.prototype.getShaderParameter;
      WebGL2RenderingContext.prototype.getShaderParameter=function(shader,pname){
        if(pname===this.COMPILE_STATUS)return false;
        return originalShader.call(this,shader,pname);
      };
    """
    failure = BrowserSession()
    try:
        failure.request("POST", "/chromium/send_command_and_get_result", {"cmd": "Page.addScriptToEvaluateOnNewDocument", "params": {"source": failure_source}})
        failure.open(HERE / "index.html")
        wait_until(failure, "return window.CalderDemo.getReport().events.some(x=>x.event==='renderer_unavailable')", "hard compile failure did not reach preserved SVG")
        denied = failure.execute("return {report:window.CalderDemo.getReport(),canvasHidden:document.getElementById('scene-canvas').hidden,status:document.getElementById('render-status').textContent,rendererState:document.getElementById('render-status').dataset.rendererState,articles:document.querySelectorAll('article[data-content-id^=\"view-\"]').length,visiblePosters:[...document.querySelectorAll('#scene svg')].filter(x=>!x.hasAttribute('hidden')).length}")
        if denied["report"]["backend"] is not None or not denied["canvasHidden"] or denied["visiblePosters"] != 1 or denied["articles"] != 3 or denied["rendererState"] != "unavailable":
            raise AssertionError(f"compiler plus Canvas-denied failure did not preserve valid SVG baseline: {denied}")
        if len(denied["report"]["errors"]) != 1 or denied["report"]["errors"][0]["kind"] != "webgl_initialization_failed" or denied["report"]["last_frame"] is not None:
            raise AssertionError(f"active shader failure was not captured with semantic/no-frame distinction: {denied}")
        for _ in range(2):
            failure.execute("window.CalderDemo.useCanvas('repeated fallback failure');return window.CalderDemo.getReport();")
            if failure.execute("return window.CalderDemo.getReport().backend") is not None:
                raise AssertionError("a null Canvas2D context was presented as a valid backend")
        failure.execute("document.getElementById('scene').scrollIntoView({block:'center'});return true;")
        failure.screenshot(output_root / "qa-renderer-unavailable.png")
        captures.append("qa-renderer-unavailable.png")
        denied["page_errors"] = assert_no_uncaught(failure, "compile failure with Canvas2D denied")
        failure.execute("window.allowCanvas2d=true;window.CalderDemo.useCanvas('recovery-after-failure');return true;")
        recovered = failure.execute("return {report:window.CalderDemo.getReport(),contextFamilyReset:document.getElementById('scene-canvas').getContext('webgl2')===null,status:document.getElementById('render-status').textContent}")
        if recovered["report"]["backend"]["kind"] != "canvas2d" or not recovered["report"]["backend"]["context_valid"] or not recovered["contextFamilyReset"]:
            raise AssertionError(f"fallback did not allocate/validate a fresh native canvas context: {recovered}")
        assert_frame_current(recovered["report"], "fresh Canvas2D after shader failure")
        for _ in range(2):
            failure.execute("window.CalderDemo.useCanvas('repeat valid fallback');")
            assert_frame_current(failure.execute("return window.CalderDemo.getReport()"), "repeat valid Canvas2D fallback")
        failure.execute("document.getElementById('scene').scrollIntoView({block:'center'});return true;")
        failure.screenshot(output_root / "qa-renderer-recovery.png")
        captures.append("qa-renderer-recovery.png")
        recovered["page_errors"] = assert_no_uncaught(failure, "fresh Canvas2D failure and recovery")
        result["renderer_denied_then_recovered"] = {"denied": denied, "recovered": recovered}
    finally:
        failure.close()

    absent = BrowserSession()
    try:
        absent.request("POST", "/chromium/send_command_and_get_result", {"cmd": "Page.addScriptToEvaluateOnNewDocument", "params": {"source": "HTMLCanvasElement.prototype.getContext=function(){return null;};"}})
        absent.open(HERE / "index.html")
        no_gpu = absent.execute("return window.CalderDemo.getReport()")
        if no_gpu["backend"] is not None or no_gpu["renderer_error"] is not None or no_gpu["errors"] != []:
            raise AssertionError(f"headless/no-GPU baseline misclassified as active renderer failure: {no_gpu}")
        result["no_gpu_only"] = no_gpu
        assert_no_uncaught(absent, "headless no-GPU baseline")
    finally:
        absent.close()
    result["directed_captures"] = captures
    (output_root / "regression.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--expected", type=Path, help="Compare a previous browser report; regenerate temporary PNGs")
    parser.add_argument("--regressions-only", action="store_true", help="Run only the QA interleaving and renderer failure/recovery cases")
    args = parser.parse_args()
    args.output_root.mkdir(parents=True, exist_ok=True)
    if args.regressions_only:
        regression = run_qa_regressions(args.output_root)
        print(json.dumps({"state": regression["state"], "cases": sorted(regression), "directed_captures": regression["directed_captures"]}))
        return
    report = {
        "schema": "calder-browser-runtime/v1", "result": "pass",
        "claim_boundary": "Headless Chromium on local X11 build with real WebGL2 and forced no-WebGL Canvas2D/SVG paths. Not Firefox/Safari, physical-device, assistive-technology, FPS or independent-QA evidence.",
        "evidence_version": "1.1.0",
        "source_hashes": {name: digest_file(HERE / name) for name in EXPECTED_HASH_FILES},
        "captures": [], "views": [], "inventory": [], "negative_checks": [],
    }

    def save_capture(browser, name, full=False, scene=False):
        if scene:
            browser.execute("document.getElementById('scene').scrollIntoView({block:'center'});return window.scrollY;")
        path = args.output_root / name
        browser.screenshot(path, full=full)
        if path.stat().st_size < 500:
            raise AssertionError(f"empty browser capture {path}")
        report["captures"].append({"path": name, "sha256": digest_file(path), "bytes": path.stat().st_size, "direct_visual_review": False})

    browser = BrowserSession()
    try:
        report["runtime"] = {"chromium": browser.chromium_version, "chromedriver": browser.driver_version, "webdriver_session_id": getattr(browser, "session", None), "network_url_required": False}
        browser.viewport(1440, 1000)
        browser.open(HERE / "index.html")
        wait_until(browser, "return !!window.CalderDemo && !!window.CalderDemo.getReport().backend", "enhancement did not initialize")
        initial = browser.execute("return window.CalderDemo.getReport()")
        if initial["backend"]["kind"] != "webgl2" or initial["state"]["view"] != "overview" or initial["state"]["revision"] != 0:
            raise AssertionError(f"real initial WebGL2 state unavailable: {initial}")
        report["gpu"] = initial["backend"]["info"]
        report["inventory"].append(dom_inventory(browser, "desktop-overview"))
        state = initial["state"]
        before_downshift = browser.execute("return window.CalderScene.apply(arguments[1],arguments[0],{type:'renderer_downshift'})", state, json.loads((HERE / "fixture.json").read_text(encoding="utf-8")))
        if before_downshift != state:
            raise AssertionError("renderer downshift changed semantic state")
        report["negative_checks"].append({"check_id": "renderer-downshift-state-identity", "state": "pass"})
        save_capture(browser, "desktop-overview.png", scene=True)
        for view in ("flow", "service"):
            old_revision = browser.execute("return window.CalderDemo.getState().revision")
            browser.execute("window.CalderDemo.setView(arguments[0]);return true;", view)
            wait_until(browser, f"return window.CalderDemo.getState().view==='{view}' && window.CalderDemo.getState().revision>{old_revision}", f"view {view} did not commit")
            time.sleep(0.12)
            timing = browser.execute("return window.CalderDemo.pollGpuTiming()")
            current = browser.execute("return window.CalderDemo.getReport()")
            pixels, png = canvas_readback(browser)
            if timing is not None and (timing.get("disjoint") or timing.get("elapsed_ns", 0) <= 0):
                raise AssertionError(f"invalid GPU timing for {view}: {timing}")
            report["views"].append({"view": view, "state": current["state"], "frame": current["last_frame"], "pixels": pixels, "gpu_timing": timing})
            (args.output_root / f"canvas-{view}.png").write_bytes(png)
            report["captures"].append({"path": f"canvas-{view}.png", "sha256": digest_bytes(png), "bytes": len(png), "direct_visual_review": False, "origin": "WebGL readPixels/toDataURL actual canvas"})
            save_capture(browser, f"desktop-{view}.png", scene=True)
            report["inventory"].append(dom_inventory(browser, f"desktop-{view}"))
        pixel_hashes = [item["pixels"]["png_sha256"] for item in report["views"]]
        if len(pixel_hashes) != len(set(pixel_hashes)):
            raise AssertionError("view states produced identical canvas pixels")
        camera = browser.execute("return {...window.CalderDemo.getState().camera}")
        browser.execute("window.CalderDemo.setView('flow');window.CalderDemo.selectQuality('draft');return true;")
        time.sleep(0.15)
        draft_state = browser.execute("return window.CalderDemo.getReport()")
        draft_pixels, draft_png = canvas_readback(browser)
        browser.execute("window.CalderDemo.selectQuality('detail');return true;")
        time.sleep(0.12)
        detail_state = browser.execute("return window.CalderDemo.getReport()")
        detail_pixels, detail_png = canvas_readback(browser)
        if draft_state["last_frame"]["primitive_vertices"] >= detail_state["last_frame"]["primitive_vertices"] or draft_pixels["png_sha256"] == detail_pixels["png_sha256"]:
            raise AssertionError("quality tiers did not change generated geometry/pixels")
        report["quality_pixel_check"] = {"camera_before": camera, "draft_state": draft_state["state"], "detail_state": detail_state["state"], "draft_frame": draft_state["last_frame"], "detail_frame": detail_state["last_frame"], "different_pixels": True, "draft_sha256": draft_pixels["png_sha256"], "detail_sha256": detail_pixels["png_sha256"]}
        browser.execute("window.CalderDemo.setView('overview');window.CalderDemo.setView('service');return true;")
        time.sleep(0.18)
        interrupted = browser.execute("return window.CalderDemo.getReport()")
        event_kinds = [item["event"] for item in interrupted["events"]]
        if "interrupted_view" not in event_kinds or interrupted["state"]["view"] != "service":
            raise AssertionError("stale transitional view committed after interruption")
        report["negative_checks"].append({"check_id": "queued-view-interruption", "state": "pass", "events": event_kinds})

    finally:
        report["browser_logs"] = browser.logs()
        browser.close()

    fallback = BrowserSession()
    try:
        fallback.request("POST", "/chromium/send_command_and_get_result", {"cmd": "Page.addScriptToEvaluateOnNewDocument", "params": {"source": "const originalGetContext=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(type,...args){if(type==='webgl2')return null;return originalGetContext.call(this,type,...args);};"}})
        fallback.open(HERE / "index.html")
        wait_until(fallback, "return !!window.CalderDemo && window.CalderDemo.getReport().backend && window.CalderDemo.getReport().backend.kind==='canvas2d'", "forced no-WebGL Canvas2D downshift did not execute")
        value = fallback.execute("return window.CalderDemo.getReport()")
        if value["backend"]["kind"] != "canvas2d" or value["backend"]["info"]["reason"] != "WebGL2 unavailable":
            raise AssertionError(f"wrong no-WebGL downshift: {value}")
        report["no_webgl"] = {"forced_probe": "getContext('webgl2') returns null", "actual_backend": value["backend"], "state": value["state"], "status": fallback.execute("return document.getElementById('render-status').textContent")}
        report["inventory"].append(dom_inventory(fallback, "forced-no-webgl-canvas"))
        save_capture(fallback, "canvas2d-downshift.png", scene=True)
    finally:
        fallback.close()

    reduced = BrowserSession()
    try:
        reduced.reduced(True)
        reduced.viewport(390, 844)
        reduced.open(HERE / "index.html")
        wait_until(reduced, "return !!window.CalderDemo && window.CalderDemo.getReport().reduced_motion", "reduced motion did not initialize")
        first = reduced.execute("return {state:window.CalderDemo.getState(),report:window.CalderDemo.getReport(),canvas:document.getElementById('scene-canvas').hidden,status:document.getElementById('render-status').textContent,events:document.documentElement.dataset.motion}")
        if first["state"]["motion"] != "reduced" or first["report"]["backend"] is not None or not first["canvas"] or first["report"]["last_frame"] is not None:
            raise AssertionError(f"reduced motion was not flat before first frame: {first}")
        if [item["event"] for item in first["report"]["events"]] != ["reduced_motion"]:
            raise AssertionError("reduced motion queued an animation frame")
        report["inventory"].append(dom_inventory(reduced, "reduced-motion-390-before-first-frame"))
        reduced.key("\ue004")
        if "skip-link" not in reduced.execute("return document.activeElement.className"):
            raise AssertionError("first mobile Tab did not focus the skip link")
        reduced.key("\ue007")
        if reduced.execute("return document.activeElement.id") != "explanation":
            raise AssertionError("mobile skip-link Enter did not reach full explanation")
        reduced.execute("document.querySelector('[data-view-control=flow]').click();return true;")
        flow_immediate = reduced.execute("return window.CalderDemo.getState()")
        if flow_immediate["view"] != "flow" or not reduced.execute("return window.CalderDemo.getReport().last_frame===null"):
            raise AssertionError("reduced-motion view selection created animated frames")
        static_selected_view = reduced.execute("const posters=[...document.querySelectorAll('#scene svg[data-view]')].filter((poster)=>!poster.hasAttribute('hidden'));return posters.length===1 && !posters[0].hasAttribute('hidden') ? posters[0].dataset.view:null;")
        if static_selected_view != "flow":
            raise AssertionError("reduced-motion view selection did not update the original static SVG")
        save_capture(reduced, "reduced-motion-mobile.png", scene=True)
        report["reduced_motion"] = {"first": first, "flow_immediate": flow_immediate, "static_selected_view": static_selected_view, "skip_target": "explanation", "animated_frames": 0}
    finally:
        reduced.close()

    no_renderer = BrowserSession()
    try:
        no_renderer.request("POST", "/chromium/send_command_and_get_result", {"cmd": "Page.addScriptToEvaluateOnNewDocument", "params": {"source": "HTMLCanvasElement.prototype.getContext=function(){return null;};"}})
        no_renderer.open(HERE / "index.html")
        wait_until(no_renderer, "return !!window.CalderDemo && document.getElementById('render-status').dataset.rendererState==='unavailable'", "absent-renderer baseline did not initialize")
        report["absent_renderer"] = no_renderer.execute("return {state:window.CalderDemo.getState(),backend:window.CalderDemo.getReport().backend,hidden:document.getElementById('scene-canvas').hidden,status:document.getElementById('render-status').textContent}")
        if report["absent_renderer"]["backend"] is not None or not report["absent_renderer"]["hidden"]:
            raise AssertionError("absent renderers were reported as available")
    finally:
        no_renderer.close()

    responsive = BrowserSession()
    try:
        report["responsive_runtime"] = {"chromium": responsive.chromium_version}
        for width, height, name in ((390, 844, "mobile-layered.png"), (720, 1100, "zoom-200-equivalent.png"), (320, 800, "narrow-layered.png")):
            responsive.viewport(width, height)
            responsive.open(HERE / "index.html")
            wait_until(responsive, "return !!window.CalderDemo && !!window.CalderDemo.getReport().state", "responsive state absent")
            report["inventory"].append(dom_inventory(responsive, name.removesuffix(".png")))
            save_capture(responsive, name, scene=True)
        responsive.viewport(1440, 1000)
        responsive.open(HERE / "sequence.html")
        sequence_dom = dom_inventory(responsive, "desktop-flat-sequence")
        actual_sequence = responsive.execute("return [...document.querySelectorAll('article[data-content-id^=\"view-\"]')].map((article)=>{const copy=article.querySelector('.sequence-copy')||article;return {id:article.dataset.contentId,text:copy.innerText.replace(/\\s+/g,' ').trim()};})")
        if actual_sequence != report["inventory"][0]["canonical"]:
            raise AssertionError("flat sequence and layered scene do not share identical explanatory content")
        sequence_dom["canonical"] = actual_sequence
        if responsive.execute("return document.querySelectorAll('.sequence-poster').length") != 3 or responsive.execute("return document.querySelectorAll('canvas').length") != 0:
            raise AssertionError("flat alternative lacks structural panel separation")
        report["inventory"].append(sequence_dom)
        save_capture(responsive, "desktop-flat-sequence.png", full=True)
        responsive.viewport(390, 844)
        responsive.open(HERE / "sequence.html")
        report["inventory"].append(dom_inventory(responsive, "mobile-flat-sequence"))
        save_capture(responsive, "mobile-flat-sequence.png")
    finally:
        responsive.close()

    report["qa_regressions"] = run_qa_regressions(args.output_root / "directed")
    (args.output_root / "browser-runtime-v2.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if args.expected:
        previous = json.loads(args.expected.read_text(encoding="utf-8"))
        for name in EXPECTED_HASH_FILES:
            if previous["source_hashes"][name] != report["source_hashes"][name]:
                raise AssertionError(f"stale expected browser report for {name}")
        for name, record in previous.items():
            if name in ("reduced_motion", "no_webgl", "absent_renderer") and record != report[name]:
                raise AssertionError(f"current behavior differs from expected {name}")
        for name in ("same_tick", "rapid_repeats", "pointer_selection", "quality_before_after_settle", "renderer_denied_then_recovered", "no_gpu_only"):
            if previous["qa_regressions"][name] != report["qa_regressions"][name]:
                raise AssertionError(f"current QA regression behavior differs from expected {name}")
    print(json.dumps({"state": "pass", "webgl_views": len(report["views"]), "captures": len(report["captures"]), "responsive_inventories": len(report["inventory"]), "qa_regressions": report["qa_regressions"]["state"], "gpu": report["gpu"], "visual_review_required": True}))
    print(json.dumps({"state": "pass", "webgl_views": len(report["views"]), "captures": len(report["captures"]), "responsive_inventories": len(report["inventory"]), "gpu": report["gpu"], "visual_review_required": True}))


if __name__ == "__main__":
    main()
