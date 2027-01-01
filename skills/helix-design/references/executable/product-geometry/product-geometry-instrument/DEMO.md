# Product Geometry instrument — executable native reference

## Route and evidence boundary

Use `product-geometry-instrument` for **instrument readout and numeric monitoring** when an owned acquisition supplies real-to-the-subject samples, sampling law, units, thresholds and stable selection/visual roles. This package's original subject is the synthetic **K3 contact interval analyzer**. Its 33 values are authored interface data, **not** a physical oscilloscope capture, electrical calibration or marketed-hardware claim.

Evidence labels in [reference.json](reference.json):

- **[O] observed** — deterministic traces/geometry were regenerated; native structure was checked; real Tk controls executed; original X-window captures were directly inspected.
- **[P] published** — T200 records Pentagram's Rivian dashboard-numeral rationale. That is not an audience study or a license for custom glyphs/headlight shapes.
- **[I] inferred** — making numerals and geometry one measurement system is the proposed transfer, not a source recommendation.
- **[U] unresolved** — other native platforms/themes/display scaling, actual assistive technology, sustained real-time input and physical electrical behavior remain unestablished.

No Rivian glyphs/headlights, Teenage Engineering palette/product styling, third-party screenshots, fonts, icons, remote code, analytics or services are bundled. All shell/model/content is original.

## Native shell first — headless is additional evidence

The actual native entrypoint is [demo/native.py](demo/native.py), not JSON or an SVG viewer:

```sh
python3 -B demo/native.py
python3 -B demo/native.py --layout number-first
```

The original Tk shell includes a real Canvas waveform, numeric readout labels, read-only sample Combobox, previous/next and zoom buttons, a structural switch, a 33-row sample Treeview and a five-row role Treeview. Left/Right/Home/End select samples; Control-plus/minus zooms. The layout switch re-grids the same widgets and preserves selection/data. Long header/inspection labels wrap; role columns have an explicit horizontal scrollbar. The Canvas reserves a **96 px left label rail** and **44 px top status rail**: threshold labels are centered on their computed rules, sample/status text has a separate lane, acquired segments stay in the plot, and clicks in reserved rails do not change selection.

The exact observed host lock is [dependencies.lock.json](demo/dependencies.lock.json): **CPython 3.14.10** and **Tkinter/Tcl-Tk 8.6.16**. The standard-library headless core accepts Python 3.10 or newer separately. Nothing is downloaded or installed at runtime.

### Real native execution and capture

```sh
python3 -B demo/native.py --probe
python3 -B demo/native.py --smoke --output /tmp/k3-native-smoke.json
```

`--probe` creates and destroys a real Tk root; without a display it reports unavailable. The versioned optional command wraps this probe and smoke with `xvfb-run -a -s '-screen 0 1600x1000x24'` so it creates a **real isolated X11 display**, not a JSON/headless substitute, and avoids the shared host window manager becoming iconic. If Xvfb/Tk cannot create that display, the optional check is **unavailable, not a pass**; required headless verification is separate. The recorded screen was `:99.0` with `wm_state=normal`.

On the available host, [the original native smoke](expected/native-smoke.json) passed with Tk 8.6.16 / CPython 3.14.10. It exercised **nine real states** using actual Next, zoom, layout-switch and Treeview controls, including both layouts × 1180×900/900×900 × initial/sample10-zoom200 plus final pan. It verified:

- sample 10 at **2.50 ms / 650 mV**, window exactly **6..13**, eight native points and 200%;
- sample 20 at **5.00 ms / 3300 mV**, start 5 after zoom-out/pan;
- 33 sample rows, five role rows and unchanged canonical-path hash;
- in every matrix state, both selection and zoom labels are mapped and have **allocated = required height (19 px in this X11 run)**, with identical text/model selection-window in either structure; all panels and click targets remain accessible;
- threshold-label centers remain within **0.591 px** of their computed rules, all text bboxes stay on-canvas, and **zero acquired-segment/text collisions** occur across the initial 16-point and zoomed 8-point spans; the canonical-path hash is unchanged.

The reproducible evidence runtime is an isolated real **Xvfb/X11 screen at 1600×1000×24** (not a headless JSON path or a physical measurement). Original captures from that runtime were made with ImageMagick 7.1.2-39 and directly inspected:

- [Waveform-first native Tk, 900×900, sample 10 / 200%](expected/native-waveform-first.png)
- [Number-first native Tk, 900×900, sample 10 / 200%](expected/native-number-first.png)

The earlier P1 crossing, clipped low labels and missing/compressed metadata were corrected through measured allocation and reserved presentation rails, not changed samples or schematic substitutes. Both final screenshots were inspected after regeneration. They are evidence for the depicted host states only; no other desktop, physical device, screen reader or independent quality approval is depicted or implied.

## Separate deterministic headless core

```sh
python3 -B demo/core.py --layout waveform-first --format json
python3 -B demo/core.py --layout number-first --format normalized-svg
python3 -B demo/core.py --select 10 --zoom-in --format json
python3 -B demo/core.py --format report --output /tmp/k3-trace.json
python3 -B verify --output-root /tmp/product-instrument-check
```

The required `verify` imports no GUI and opens no display. It **must** check native shell presence/linkage/widgets/main-flow/lock structurally, then regenerate all core artifacts **twice** and compare expected bytes/semantics. Its report explicitly says native execution was not performed by that required runner.

Expected core evidence:

- [Waveform-first state](expected/waveform-first.json) and [number-first state](expected/number-first.json)
- [Waveform-first normalized XML](expected/waveform-first.normalized.xml) and [number-first normalized XML](expected/number-first.normalized.xml)
- [Exact 200% state](expected/zoomed-200.json) and [normalized geometry](expected/zoomed-200.normalized.xml)
- [Complete two-structure action trace](expected/trace.json)

The native structural checks and JSON/SVG exports are distinct from the optional actual native smoke. Neither substitutes for the other.

## Measurement system and same-content alternative

| Measurement role | Owned primitive | Redundant numeric/text role |
| --- | --- | --- |
| sample-trace | voltage-polyline | exact time and millivolt sample |
| selection-cursor | selection-rule-and-marker | selected index, time and voltage |
| high-threshold | high-threshold-rule | 2000 mV |
| low-threshold | low-threshold-rule | 800 mV |
| sample-state | state-band | low / transition / high text |

The acquisition interval is **250 us**. Source voltages remain integer mV; display time has exactly two decimals in ms. All 33 source points and the canonical path remain byte-identical through selection, zoom, pan and structural changes. Zoom is not just a label: **16 → 8 sample cells** changes the internal transform **2 → 4**, an exact two-times spatial scale. No smoothing, inserted extrema or cosmetic waveform is allowed.

The [number-first SVG alternative](demo/number-first.svg) places numeric reading/role rows before the relocated waveform. The real Tk switch swaps readout/waveform columns. Both structures replay the same initial state plus five actions from the one fixed [fixture](demo/fixture.json), retaining the selected source row and canonical content. The comparison question is whether the user reads a selected number first or inspects transition shape first; no universal winner is asserted.

Negative verification rejects waveform rewrite, unit drift, unrelated readout, unbound selection role, clipped labels, fractional source mV, wrong interval, out-of-range selection, missing native Canvas and open dependency ranges.

## Transfer and exclusions

Transfer **numerals and geometry as one measurement system**: start with owned samples and control law, bind every visual role to a value, use tabular numerals and explicit text states, make zoom numerically measurable, and preserve canonical acquisition under every action.

Do not copy:

- Rivian custom glyphs, elongated headlights, branded colors, logos or vehicle-interface trade dress;
- Teenage Engineering's signature palette, lowercase styling, product silhouettes or fixed motifs;
- a JSON/SVG/screenshot-only package as native coverage;
- a smoothed pulse, invented extrema, unit drift, fake zoom label or synthetic acquisition presented as physical evidence;
- a decorative shape/color mapping without a documented measurement role.

Critique further renders by checking selected readout/table/cursor agreement, threshold labels, uninterrupted state text, full note access, narrow role scrolling, and unchanged canonical hashes. Do not infer physical accuracy or independent accessibility from the captures.

The corpus-wide `INDEX.md` is intentionally absent. This package is not claimed as independent QA or aggregate completion; the shared `--complete` gate must still fail below 12 ready references.
