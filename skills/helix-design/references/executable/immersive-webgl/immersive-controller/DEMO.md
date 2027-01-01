# Immersive controller — executable native reference

## Use this reference when

A user genuinely needs to inspect a scene while view, quality and multiple input routes remain operable. This package is an **original Python/tkinter/ttk controller** for the fictitious Calder C3 corridor. It complements `immersive-progressive`; the headless core/controller are deterministic, but JSON/SVG never replaces the native shell.

The [machine-readable reference](reference.json) is the metadata source of truth.

- **[P] published** — inherited T002 research describes Bruno Simon portfolio quality settings and multiple inputs. T200 records the [root MIT license](https://github.com/brunosimon/folio-2019/blob/540f13573a6da282eae942a4c67335b97cd18970/license.md), `0.0.0` package placeholder and named dependencies at commit `540f13573a6da282eae942a4c67335b97cd18970`. T305 did not rerun the live portfolio.
- **[O] observed** — source AST/lock checks, deterministic input traces, actual Tcl/Tk widgets/actions on X11 and three directly reviewed native-window captures.
- **[I] inferred** — controllable complexity through persistent controls over one model is the proposed transfer; it does not justify turning an ordinary editor into a game.
- **[U] unresolved** — per-asset rights beyond the root MIT record and other platforms/accessibility/physical devices/performance. No portfolio code or asset is bundled, so unclear external per-asset rights do not block this original demo.

The demo and captures are original; no new OSS license is invented. No car, world, sound, model, brand, dependency tree or portfolio-specific trade dress is included.

## Two complementary inspection routes

| Persistent native route — `demo/native.py` | Command alternative — `demo/command.py` |
| --- | --- |
| Real `SceneController(tk.Tk)` with `scene_viewport = tk.Canvas(...)` | No widget construction |
| Persistent overview/flow/service and draft/balanced/detail radios | Reads the same `demo/inspection-trace.json` |
| Arrow keys orbit; `+`/`−` zoom; `1`/`2`/`3` quality; `R` reset | Applies the same sixteen normalized events |
| Pointer press/motion/release orbits; quality changes interrupt gestures | Exercises the same press/motion/quality/release sequence |
| Command Entry + **Run command**; **Reset scene** | Deterministic JSON and original reduced SVG |
| Every action reaches `core.apply_event` through `dispatch` | Calls the same `core.apply_event` and fixture |

Both use the same canonical fixture SHA-256 `65cddc2bfd2ec476869c180166134eaebed71cc4e25020c0507d02e0231451ac`. The [primary trace](expected/primary.json) and [command alternative](expected/alternative.json) are intentionally equal normalized state evidence; actual widget equality is separately observed rather than inferred.

### Real native controls, not control props

`NATIVE_MAIN_FLOW` declares the package's scene-viewport, quality-controls, select-view/select-quality, keyboard-orbit, pointer-begin/pointer-orbit/pointer-end, execute-command, reset-scene and dispatch flow. `verify` parses the actual Python AST and requires:

1. an included native Tk entry and real `tk.Canvas` viewport;
2. a direct `core.apply_event` call, with aliasing rejected;
3. every declared widget/action and the exact dependency lock;
4. normalized `self.state` writes confined to initialization/dispatch;
5. separate deterministic headless JSON/SVG and original expected output.

Pointer screen anchoring belongs to the Tk adapter, not normalized scene state. Selecting quality during pointer motion clears the active gesture and records `quality-change-cancelled-pointer`; the next release retains identical state. Another drag without a new gesture fails.

## Exact native proof and visual review

[Actual native runtime evidence](expected/native-runtime.json) records **Python 3.14.10**, **Tcl/Tk 8.6.16** (`info patchlevel`), interpreter hash, exact lock hash and **Xvfb 26.1.0-5.1**. Captures use **ImageMagick `import` 7.1.2-39 Q16-HDRI** against the ID of this package's own Tk window.

The runner performs **28 actual bound actions**: view radios, quality radios, keyboard arrows/zoom, pointer press/motion/release, the command Run button and the QA text-entry/global-shortcut cases. The first sixteen inputs continue to match the bundled trace event-for-event and state-for-state; the seventeenth independently exercises the existing command path. The remaining actions prove the editable-field and outside-Entry cases below. Nothing is passed merely by executing the pure model.

### QA 0b73681 editable-field correction

At `503620f`, typing `r` in the focused command Entry reset the whole scene to `overview/balanced/rev0`; numeric quality and zoom bindings had the same global-focus defect. All global shortcuts now pass through an explicit editable-field guard covering `Entry/TEntry/Text/Combobox/Spinbox` widgets. Normal Entry editing retains letters, digits, signs, spaces, cursor arrows, Home/End and deletion; no scene action occurs until the user explicitly invokes a command.

The real Tk regression establishes **`service/detail/rev4`**, then types `r123+-` and edits toward a `quality`/`draft` command, exercises cursor movement/Home/End/Delete/Backspace and leaves the scene **unchanged at `service/detail/rev4`**. After editing the documented command to `quality draft`, explicit Run produces **`service/draft/rev5`**. An explicit `right` command next produces yaw 40/rev6. Outside the Entry, `r`, numeric quality, plus and arrows continue to work, verified to overview/detail/rev3 in the final run. The original sixteen-event equality remains unchanged.

`native_check.py --output-root <scratch>` emits this full report and the additional scratch `native-entry-guard.png`, which shows the literal text alongside the unchanged scene. It was inspected at full size with the three fixed captures; no additional fixed PNG is added. Runtime evidence is now `evidence_version: 1.1.0`.

During repeated capture, the main `DISPLAY=:0` began returning `iconic`/unmapped new windows. The reproducible proof therefore uses a newly allocated **isolated Xvfb X11 display**. These are still actual mapped Tk widgets receiving Tk events and actual X11 window captures, not headless substitutions or remote UI operations. Optional native absence/unavailability is not a pass.

| Actual native capture | Direct observation |
| --- | --- |
| [Overview](expected/native-overview.png) | Persistent explanation, quality controls, command dock and six separated rack ports |
| [Flow/detail](expected/native-flow-detail.png) | Actual 32-segment route, detail radio, camera revision 5 and controls |
| [Service/balanced](expected/native-service.png) | Service plate, six ports and final state after sixteen recorded events |

![Final actual Tk service window](expected/native-service.png)

The implementation agent inspected all three PNGs, corrected clipped controls and stacked ports, and repeated the run. The final constant/main-flow metadata adjustments did not change scene pixels; their source hashes were refreshed explicitly. This is not independent QA, a cross-platform raster baseline, a physical keyboard/pointer test or a performance measurement.

## Dependency lock and runtime boundary

`demo/dependencies.lock.json` exactly pins:

- `cpython` **3.14.10**, system interpreter, with actual executable SHA-256 recorded in runtime evidence;
- `tkinter-tcl-tk` **8.6.16**, system adapter, with actual Tk patchlevel and widget construction evidence.

No package is downloaded or vendored. The deterministic headless core requires only the Python standard library; optional capture additionally detects already-installed Xvfb, ImageMagick and Pillow. `demo/dependencies.lock.json` does not pretend to vendor these system runtimes.

## Deterministic headless commands

Run from this package directory:

```sh
python3 -B demo/core.py --output-root /tmp/calder-controller-headless
python3 -B demo/command.py --output-root /tmp/calder-controller-command
python3 -B verify --output-root /tmp/calder-controller-verification
```

The two core routes must produce byte-identical normalized states and reduced SVG. `verify` repeats both **exactly twice**, compares five recursive deterministic hashes and all precommitted goldens, checks sixteen trace events/quality interruption and executes source-AST/lock checks without needing a display.

Deliberate negative paths cover invalid scene and quality, drag without gesture, unknown/different inputs, post-interruption drag, **golden staleness**, **camera/generator drift**, missing native entry, a headless-only shell, missing lock and a hidden main-flow core alias. Changed native/core/lock source hashes or missing/stale actual captures also fail.

The [reduced SVG](expected/reduced.svg) is original core evidence only. It is not a native screenshot and never counts as native-shell proof.

## Opt-in native interaction/capture rerun

With the exact system runtime and local tools already available:

```sh
# Open the actual persistent application and close it normally.
xvfb-run -a -s '-screen 0 1920x1200x24' \
  python3 -B demo/native.py

# Probe and execute bound widgets/actions and capture this own window.
xvfb-run -a -s '-screen 0 1920x1200x24' \
  python3 -B demo/probe_native.py
xvfb-run -a -s '-screen 0 1920x1200x24' \
  python3 -B demo/native_check.py --output-root /tmp/calder-native-rerun
```

A missing/mismatched exact runtime, unmapped display or failed real capture is an explicit unavailable/failure, not a pass. Native structural inclusion/linkage/lock checks remain mandatory independently of this optional execution.

## Transfer and limits

Transfer a shared transition model, meaningful quality geometry and persistent inspection controls. Do not copy portfolio content, turn a routine editor into a game, hide linkage behind an alias or let JSON/SVG substitute for the native shell.

Two Immersive packages do **not** complete the 12-reference corpus. `INDEX.md` is intentionally absent and reserved for T340. Independent QA is separate.
