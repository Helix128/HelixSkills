# Brutalist diagnostic — executable native reference

## Route, mechanism and evidence boundary

Use `brutalist-diagnostic` for an expert offline diagnostic where explicit conditions, legal state transitions, failed actions and keyboard recovery matter. **Raw here means visible, useful state—not broken antidesign, operating-system nostalgia or neo decoration.** An ordinary landing page or a live/safety-critical controller is outside this route.

The [machine-readable reference](reference.json) and [inspection transfer trace](reference-transfer.trace.json) preserve four evidence types:

- **[P] published** — Kate Moran's [“Brutalism and Antidesign”](https://www.nngroup.com/articles/brutalism-antidesign/) distinguishes usable brutalist design from antidesign. T200 inspected the live article on 2026-12-31. It is not a native-Tk recommendation or an asset license.
- **[I] inferred** — exposed state, no-op collision continuity and a non-drag focus route are the proposed cross-medium transfer. Implementing them does not turn the transfer into an NN/g recommendation.
- **[O] observed** — the original shared model, deterministic exports, required shell structure, actual native keyboard interactions and own-window capture were inspected with separately labeled `source`, `runtime`, `export`, `interaction` and `render` scopes.
- **[U] unresolved** — screen readers, broader platforms/themes/resizing, physical repeated input and safety-critical use are not established. OS-level network-isolation proof is also `not_run`; package-local execution is not substituted for it.

The native shell, five-event fixture, code, output SVGs, interaction record and PNG are original. The bench is fictitious and every probe is stored fixture data, not a device command. No third-party widgets, logs, font files, images or other assets are bundled. No new open-source license is asserted here.

## The native shell is required

Open the original desktop entrypoint from this package directory:

```sh
python3 demo/native.py
```

The grouped native alternative is a separate entrypoint using the same model and exact same fixture:

```sh
python3 demo/grouped.py
```

`demo/native.py` constructs a real `tk.Frame`, `ttk.Treeview`, `tk.Text`, `ttk.Button`, scrollbars and `ttk.LabelFrame` widgets. It imports `core` and drives `core.DiagnosticSession`; it is not a JSON/SVG viewer. The `native_shell`, `demo.entrypoint`, exact `native_shell.dependencies`, lock and required structural `shell_check_id` joins are in `reference.json` and checked by both the package verifier and shared validator. Removing the shell, adapter linkage or dependency lock triggers structural failures, including `native_shell_missing` where the whole record is absent.

The visible raw widgets expose text states `OPEN`, `ACKNOWLEDGED`, `RESOLVED`, reading, expected value, full selected condition/probe/action, disabled action state and a latest-announcement region. Blunt default/native widget construction is not claimed as universal accessibility. There is no live actuator connection.

### Dependencies and runtime evidence

The dependency-free headless core needs only Python 3.10+ standard library. The native GUI shell additionally needs Tkinter/Tcl-Tk and a real display. The shipped execution evidence is pinned exactly in [demo/dependencies.lock.json](demo/dependencies.lock.json):

| Part | Exact tested version | Role |
|---|---|---|
| Python stdlib Tkinter | **3.14.10** | Original adapter/shell. |
| Tcl/Tk | **8.6.16** | Real native widgets/interpreter, `x11` on the inspected host. |
| ImageMagick | **7.1.2-39 Q16-HDRI** | Optional own-window capture only; not a shell dependency. |

The versions describe the actual tested host, not a vendored runtime or guarantee of identical appearance elsewhere. Structural shell/source/lock checks do not require a display. Only actual native execution/capture may be unavailable.

## Shared deterministic model

The same `demo/core.py` executes without Tk or a display:

```sh
python3 -B demo/core.py --fixture demo/fixture.json --variant raw-flow
python3 -B demo/core.py --fixture demo/fixture.json --variant grouped-disclosure
python3 -B demo/core.py --fixture demo/fixture.json --variant raw-flow --format svg --output /tmp/raw-state.svg
python3 -B demo/core.py --fixture demo/fixture.json --variant grouped-disclosure --format svg --normalized --output /tmp/grouped-state.xml
```

Five original events begin with open, acknowledged or resolved states. The scripted actions:

1. select `air-feed` and acknowledge it;
2. repeat acknowledge and record `already-acknowledged` with identical before/after semantic-state hashes;
3. evaluate the failing probe and retain `acknowledged`;
4. select `return-sensor` with `next-open`, acknowledge and pass its probe to `resolved`;
5. attempt acknowledge on that resolved record and retain state/focus with `invalid-transition`;
6. focus the readable `announce` target.

The exported states and focus are available as text and SVG rather than hue alone. The deterministic script does **not** imply actual Tk behavior; the optional real shell run below provides separate widget interaction evidence.

### Focus and keyboard order

The explicit seven-stop sequence is:

```text
event-tree → event-detail → acknowledge → recheck
→ next-open → toggle-layout → announce
```

- Tree Up/Down navigates events; explicit Home/End bindings select the first/last event on X11; Left/Right discloses groups.
- Alt+A acknowledges; Alt+R rechecks; Alt+N selects next open; Alt+G changes hierarchy. **Alt+N remains the explicit next-open action, not Home/End navigation.**
- Each action button has an explicit Return binding activating that action; native Space behavior is unchanged.
- F6 advances from the **actual focused widget**, using `focus_get()` and synchronized `FocusIn`, not stale model state. Tab moves native focus independently and the same FocusIn synchronization updates the model.
- The detail Text widget accepts focus and can be scrolled by keyboard. No drag path is required.

The real smoke compares `root.focus_get()` with the model's focus after each generated key event, including independent focus changes, Tab, F6, Return and Home/End.

Before any input-focus request or key event, `prepare_native_window` maps the **root, event tree and Acknowledge button** using real Tk `Map` events and `wait_variable`, with a bounded `after(2000, ...)` deadline rather than a sleep. The smoke then initializes event-tree focus and verifies the actual model/widget target before generating **every** key. Its total deadline is 40 seconds, inside the captured-reference optional 45-second runner and the original 15-second probe budget. A mapping, interaction or timeout failure is a genuine failure, not `unavailable`, and Return is never replaced by `invoke()`. The first key report records `open → acknowledged`, with both model and actual focus at `recheck`.

### Logical font resource and observable widths

Tk named fonts are logical resources, not literal font families. The shell resolves `nametofont("TkFixedFont")` and gives the **same logical name** to Treeview, detail and announcement text. It never redefines the user's `TkFixedFont`, changes a client fontconfig/desktop preference, installs a font or assumes a global scale. Heading choices use derived per-shell font objects rather than passing the logical name as a physical family.

The old tuple `("TkFixedFont", 9)` accidentally asks Tk for a *literal family* named `TkFixedFont`; in the reproduction it resolved to **Noto Sans 9** and `ACKNOWLEDGED=100`. The correctly resolved named resource in the retained Xvfb profile is **Noto Sans Mono 10**, with `ACKNOWLEDGED=96`. These are different observed resolutions, not interchangeable evidence, and the earlier 148-pixel value is not preserved as a universal invariant or asserted as proof of an undocumented distinct profile.

The retained generator checks that the actual Treeview font family, size, weight and slant match that named resource. After all states and routes, it requires **every** text column's measured content plus `max(10px, measured two spaces)` to fit its actual column width. `ACKNOWLEDGED` must be the maximum measured state without hardcoding its pixel count. In this profile its guard is 96 + 16 = **112 ≤ 170**, not a requirement to choose 148, 100 or 96 elsewhere. A separate copied-source clipping case must still fail with actual font-dependent widths and no PNG; it is not reported unavailable.

## Same-content structural alternative

| Decision | Raw-flow primary | Grouped-disclosure alternative |
|---|---|---|
| Hierarchy | Five flat event children | Attention and ledger parents around the same five event children |
| Content | Five original event records and exact source strings | The identical five records and semantic-content hash |
| Actions/states | Same transition policy and final states | Same transition policy and final states |
| Focus | Seven named targets | Same seven named targets |
| Comparison question | Is flat machine order clearest? | Does parented attention/history disclosure aid recovery without erasure? |

The comparison changes hierarchy and indentation, not palette. The native Alt+G smoke checks all five event IDs in either hierarchy and expects the **opposite** of the initial variant. Neither hierarchy is declared a usability winner.

The [primary native capture](expected/native-smoke.png) shows the **grouped** end state after scripted `raw-flow → grouped-disclosure`. The [grouped-start capture](expected/native-grouped-smoke.png) shows the **raw** end state after `grouped-disclosure → raw-flow`, proving both directions rather than assuming grouped is always final. Headless primary evidence remains `raw-flow`; these runtime directions are separately labeled.

## Required verification and expected artifacts

From anywhere, including a copied installed skill:

```sh
python3 -B /path/to/brutalist-diagnostic/verify --output-root /tmp/brutalist-diagnostic-check
```

The runner performs two generations, exact expected comparisons and fail-closed semantic/structural tests, writing only below the chosen scratch root. Expected definitions and SHA-256 bytes are in [reference.json](reference.json):

| Evidence | What it establishes | What it does not establish |
|---|---|---|
| [Raw model JSON](expected/raw-flow.json) | Concrete state/action/collision/focus script and exact fixture hash. | Actual native widgets or device behavior. |
| [Grouped model JSON](expected/grouped-disclosure.json) | Same events/actions under two disclosure parents. | A task-performance winner. |
| [Raw state SVG](expected/raw-flow.state.svg) and [normalized XML](expected/raw-flow.normalized.xml) | Direct deterministic raw state/focus geometry. | A GUI screenshot. |
| [Grouped state SVG](expected/grouped-disclosure.state.svg) and [normalized XML](expected/grouped-disclosure.normalized.xml) | Deterministic hierarchical state/focus geometry. | Native interaction behavior. |
| [Native shell structure](expected/shell-structure.json) | Original AST/widgets/actions/core linkage/alternate entrypoint/exact dependency lock, plus negative shell checks. | Display execution or rendered quality. |

Negative checks cover missing selection/focus targets, illegal transitions, unknown operations, no-open traversal, duplicate event IDs, non-structural and content-mutated alternatives, state/focus SVG mutations, bad variants, missing core/widget/dependency pins, `'TkFixedFont'` treated as a literal family, and declining-window map/readiness. JSON map ordering does not erase the explicit focus-order array. The repository-owned `tests/test_brutalist_native_contract.py` adds persistent real-Xvfb initialization, first-Return, named-font, 19-route, PNG, cleanup and clipping-regression coverage without mocking Tk.

Shared validation from a checkout or installed skill containing the shared schema/scripts:

```sh
python3 -B skills/helix-design/scripts/validate_references.py \
  --root skills/helix-design/references/executable \
  --report /tmp/brutalist-references-report.json
```

The shared validator independently copies each package and runs its required verification twice. No alternate aggregate pass or corpus-completeness result is claimed.

## Actual private X11 optional check

The inspected runtime includes Xvfb and real Tk 8.6.16. Use a private display so startup does not depend on a current desktop/window focus; no host or user-display/font setting is rewritten:

```sh
xvfb-run -d -s '-screen 0 1920x1200x24' python3 -B demo/native.py --probe
xvfb-run -d -s '-screen 0 1920x1200x24' python3 -B demo/native.py --smoke --output-root /tmp/brutalist-native-smoke
xvfb-run -d -s '-screen 0 1920x1200x24' python3 -B demo/native.py --variant grouped-disclosure --smoke --output-root /tmp/brutalist-native-grouped-smoke
xvfb-run -d -s '-screen 0 1920x1200x24' python3 -B demo/grouped.py --smoke --output-root /tmp/brutalist-grouped-entrypoint-smoke
```

An absent Xvfb/Tk runtime may be reported `unavailable`. A present runtime whose map, widget action, font fit or timeout fails is a **failure**, never a pass or an availability excuse. Lifecycle cleanup is bounded; creation of a real window is only a probe, not a GUI-behavior result.

The retained [native interaction JSON](expected/native-smoke.json) and [own-window PNG](expected/native-smoke.png) record:

- **19 checked keyboard/state/focus steps per initial variant**, using real generated Tk events;
- Return on independently focused Acknowledge, Alt actions, both no-op collisions and failing/passing recovery;
- actual Home/End first/last selection and Tab plus F6 after independent focus changes;
- both hierarchy directions with all five event IDs preserved;
- an original ImageMagick capture of only this application's native window at **1560×940** for each direction.

The analogous [grouped-start interaction JSON](expected/native-grouped-smoke.json) records `grouped-disclosure → raw-flow` through `demo/grouped.py`; `demo/native.py --variant grouped-disclosure --smoke` was separately executed with exit 0.

**Late dynamic measurements:** after all states and focus routes, `OPEN`, `ACKNOWLEDGED` and `RESOLVED` are all measured through the resolved named tree font. In the retained profile their widths are 32/96/64 px and the computed two-space margin is 16, but those pixels remain evidence for that root/profile only. The guard checks ACKNOWLEDGED as the maximum measured state and each content-plus-margin fit immediately before capture. Clipping or incorrect logical-font resolution fails; a numerical target does not manufacture a pass.

Direct image inspection confirmed complete `ACKNOWLEDGED` text in both retained directions and the visible selected full condition/action. `Text.dlineinfo` still guards final source-character visibility. These focused X11 runs do not establish screen-reader behavior, another platform/theme, comprehensive resizing, rapid physical input, device safety or independent QA.

## Transfer and exclusions

Transfer the mechanism when useful elsewhere; adopting brutalist styling is not required:

- expose state, reading, expectation and allowed next action in text;
- name collisions and make illegal actions no-ops with selection/focus continuity;
- specify and exercise a non-drag focus route against actual native widgets;
- compare same-content structural grouping without erasing history;
- place raw structure in a separate conceptual lane from neo decoration and antidesign;
- inspect actual pixels and content fitting in addition to model/source checks.

Do not copy NN/g text/assets, invent a retro OS identity, make state color-only, deliberately obstruct navigation, create universal offset-shadow styling, treat a headless file as a native shell, or map this simulated bench to actuators/safety-critical operation. Trace, evidence and unknown fields record those boundaries in machine-readable form.

## Remaining unavailable checks

| Check | Exact status and limit |
|---|---|
| Screen reader | `not_run`: no assistive-technology announcement was tested. Native Text focusability is not a screen-reader pass. |
| Broader native behavior | `not_run`: alternate themes/platforms and comprehensive resize/long-copy physical-key input checks were not exercised. |
| Live/safety-critical control | `not_implemented`: no device driver, actuator or safety case exists; original simulation only. |
| OS-isolated offline proof | `not_run`: no new T303 unshare/network sentinel. Standard-library local execution alone does not prove isolation. |
