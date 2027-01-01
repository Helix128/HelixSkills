# Immersive progressive — executable reference

## Use this reference when

Depth helps explain an actual spatial task, but the work must remain readable without JavaScript, animation or a GPU. `immersive-progressive` teaches alignment of a **fictitious Calder C3** inlet, mixing chamber and six-port rack. Its dimensions are invented teaching content, not an engineering specification or fluid simulation. Do not use the scene as a decorative hero, remote 3D product shell, form, preloader or scroll hijack.

The [machine-readable reference](reference.json) is the metadata source of truth. The complementary `immersive-controller` package adds persistent inspection controls over the same original semantic fixture.

- **[P] published** — T200's [abeto/Igloo account](https://www.awwwards.com/igloo-inc-case-study.html) describes grey/untextured previs and continual performance work. T305 did not newly observe that site's rendering or copy its template/code/assets.
- **[O] observed** — original deterministic HTML/JSON/SVG generation, mutation checks, actual Chromium WebGL2/Canvas2D execution, pixel readback and all 12 local PNGs inspected by the implementation agent using River `view_image`.
- **[I] inferred** — separating scene semantics from renderer capability and comparing layered depth with a flat sequence is the proposed transfer, not a source rule or comprehension result.
- **[U] unresolved** — other engines/devices, screen readers, physical GPUs and performance. The observed context exposed no timer extension, so **no frame timing or FPS is claimed**.

Source reuse is `reference-only`; the demo/assets/captures are original. No new OSS license is invented. Calder's text, geometry, shaders and portraits were not copied from any source or brand.

## Open the two structural compositions

Open [the layered primary](demo/index.html) or [the flat sequence](demo/sequence.html) directly from disk. There is no server, build, install, remote script, remote font/image/shader or Three.js dependency.

Both read [the same canonical fixture](demo/fixture.json), SHA-256 `65cddc2bfd2ec476869c180166134eaebed71cc4e25020c0507d02e0231451ac`, containing three explanations, three cameras, three quality tiers and six ordered ports.

| Decision | Layered primary | Flat sequence alternative |
| --- | --- | --- |
| Composition | One spatial stage beside the source-ordered explanations | Three independent SVG-plus-copy setup panels |
| Controls | Three live view buttons; DOM text remains outside canvas | No scene controller; scan the panels in order |
| Baseline | Original inline SVG, then optional WebGL2/Canvas2D | Static inline SVG only |
| Content | Exactly the same fixture records, dimensions and port order | Exactly the same records, dimensions and port order |
| Comparison | Does persistent depth help establish/mix/service relationships? | Is a simple three-step sequence clearer? |

This is a structural alternative, not a palette swap. No usability winner is asserted.

![Three independent panels in the flat alternative](expected/desktop-flat-sequence.png)

## Runtime behavior and accessibility boundary

- The HTML starts with **all explanatory text and an inline SVG poster**. The canvas is hidden. No glyph, label or required action is trapped in canvas.
- WebGL2 uses original inline shaders and generated box/route geometry. The mixing route is an explanatory overlay, not a simulation. Canvas2D draws the same corridor when WebGL2 is unavailable. With neither context, SVG/HTML remain.
- Reduced motion is checked **before context creation**. It leaves `backend=null`, `last_frame=null`, zero enhancement frames and the original SVG. Three original static posters remain included; selecting a view switches the visible poster synchronously without creating a canvas frame.
- A Tab+Enter skip route reaches `#explanation`, which contains the full text. Ordinary vertical scrolling is preserved; deterministic checks reject `scroll-behavior` additions.
- Quality tiers change generated route segments (8/16/32), not canonical text. View/camera/quality remain normalized while GPU/backend diagnostics live only in runtime evidence.

DOM geometry was checked at **1440, 720, 390 and 320 CSS px**, with no page overflow or visible text-box overlap. The 720px run is a 200%-equivalent reflow from a 1440px baseline, not proof of every browser zoom mode. The reduced-motion capture below is real Chromium at 390px before the first optional frame:

![Reduced-motion original SVG before any enhancement frame](expected/reduced-motion-mobile.png)

## Actual WebGL/GPU evidence

The pinned [browser runtime report](expected/browser-runtime.json) records:

- Chromium **159.0.8154.112** and matching ChromeDriver **159.0.8154.112**;
- WebGL **2.0 / GLSL ES 3.00**;
- ANGLE/Vulkan **SwiftShader Device (Subzero)**, reported as software rendering—not a physical-GPU claim;
- `EXT_disjoint_timer_query_webgl2=false`, hence no timing value;
- distinct readback pixels for flow and service, and distinct draft/detail vertex counts and pixels;
- forced `getContext('webgl2') → null` with actual Canvas2D output, a separate both-contexts-null SVG baseline, reduced motion and staged-view interruption;
- file-scheme resources, responsive DOM inventories and direct-review IDs for all 12 original PNGs.

| Example | Direct observation |
| --- | --- |
| [WebGL overview](expected/desktop-overview.png) | Corridor and separated 2×3 sensor rack; correct overview control |
| [WebGL flow](expected/desktop-flow.png) | Amber route crosses the mixing shell and reaches the rack |
| [Actual flow canvas readback](expected/canvas-flow.png) | Pixels read from the WebGL canvas itself, not only the DOM screenshot |
| [WebGL service](expected/desktop-service.png) | Ghosted chamber and coral service plate |
| [Canvas2D downshift](expected/canvas2d-downshift.png) | Same corridor after deliberately removing WebGL2 |
| [390px layered](expected/mobile-layered.png) | Text, three controls and scene retained without horizontal crop |
| [720px zoom equivalent](expected/zoom-200-equivalent.png) | One-column reading reflow with no overlap |
| [320px narrow](expected/narrow-layered.png) | Controls stack and scene stays contained |

Direct review corrected capture framing, an incorrect depth sign, an occluded route, overlapping rack ports and Canvas2D vertical projection. The final images were revisited, not accepted from hashes alone. This remains implementation-agent visual review, not independent QA.

## QA 0b73681 interleaving and renderer-failure correction

Independent QA reproduced two real defects at `503620f`. The directed before/after checks now form part of the optional runtime and the focused unit suite:

- **Pending view + quality:** previously `setView('flow')` followed by `selectQuality('detail')` settled at `flow/balanced/rev1`. Now the pending completion recomputes `select_view` from the **current normalized state**, immediately after quality it is `overview/detail/rev1`, and its resolved Promise/frame settles at **`flow/detail/rev2`**. The flow-detail frame records matching camera/revision and **1512 vertices** (base 360 + 32×36). Rapid same-tick selections resolve two superseded Promises as interrupted and only the latest commits. Successive DOM pointer selections keep button, image and current frame aligned; quality before and after settling is preserved.
- **Shader/context lifecycle:** previously a forced WebGL compile failure attempted `getContext('2d')` on the same canvas, set a fake `canvas2d` backend and threw an uncaught error. Backend construction now requires a valid context and a **fresh canvas** when changing context families. Actual Canvas2D is announced only after a successful render; otherwise `backend=null`, `last_frame=null`, the original SVG/HTML stay readable and errors appear in `getReport().errors`. Repeated failures/retries and recovery were executed with **zero uncaught SEVERE page errors**. No-GPU absence is kept distinct from active renderer failure.

Use the exact directed regression command (no new files are added to the fixed package):

```sh
python3 -B demo/browser_check.py --regressions-only --output-root /tmp/calder-browser-regressions
```

It writes `regression.json` plus scratch `qa-quality-sequence.png`, `qa-renderer-unavailable.png` and `qa-renderer-recovery.png`. The full optional runner also executes these regressions and records the result as `evidence_version: 1.1.0`. Fixed expected images remain the original twelve files and were regenerated/reinspected after the lifecycle fix.

## Deterministic commands

Run from this package directory:

```sh
python3 -B demo/core.py --variant layered --report --output /tmp/calder-primary.json
python3 -B demo/core.py --variant sequence --report --output /tmp/calder-alternative.json
python3 -B demo/core.py --reduced-svg --output /tmp/calder-reduced.svg
python3 -B demo/core.py --variant layered --output /tmp/calder-layered.html
python3 -B demo/core.py --variant sequence --output /tmp/calder-sequence.html
python3 -B verify --output-root /tmp/calder-progressive-verification
```

`verify` runs the core **exactly twice** into `run-1/` and `run-2/`. It compares six recursive deterministic file hashes, exact precommitted JSON/SVG/current HTML bytes, current browser source/capture hashes and semantic invariants. It does not overwrite `expected/` and does not require a display or browser.

Deliberate negative cases include invalid scene layers/count, invalid quality, non-integer orbit, input differences, absent renderer, canonical copy drift, skin-only sequence mutation, scroll hijack, missing reduced motion, **stale golden bytes** and **semantic generator drift**. A stale browser runtime, changed capture hash or missing visual-review record also fails. Generating a fresh expected file and comparing it to itself is not accepted as proof.

Expected deterministic artifacts: [primary](expected/primary.json), [same-content alternative](expected/alternative.json) and [reduced SVG](expected/reduced.svg).

## Opt-in local browser rerun

No packages are installed or downloaded. Use only already installed executables:

```sh
python3 -B demo/probe_browser.py
python3 -B demo/browser_check.py \
  --output-root /tmp/calder-browser-rerun \
  --expected expected/browser-runtime.json
```

The probe returns nonzero/unavailable unless a real WebGL2 context is created. An installed browser alone is not a pass. The optional run executes WebGL/Canvas, responsive and fallback routes in scratch space and checks current-demo freshness; actual environment diagnostics remain outside deterministic core output. Missing optional runtimes/pixels are never promoted to a pass.

## Transfer, exclusions and remaining limits

Transfer the reading-first staged model and same-content structural comparison. Do **not** copy the source preloader, scroll choreography, branding or imagery; do not import remote dependencies or invent product claims, a native-shell substitute, an accessibility pass or a GPU benchmark.

Two Immersive packages do **not** complete the 12-reference corpus. `INDEX.md` is intentionally absent and reserved for T340. Independent QA and corpus coverage remain separate from this package's passing checks.
