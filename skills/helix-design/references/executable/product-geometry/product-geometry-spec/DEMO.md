# Product Geometry spec — executable reference

## Route and evidence boundary

Use `product-geometry-spec` for **product configuration and specification comparison** only when an owned part supplies measurable dimensions, tolerances, datums or rules. The subject here is the original synthetic **K3 bench calibration key module**, not a marketed product or a certified manufacturing drawing. Stop rather than adding decorative shapes when that subject data is absent.

Evidence labels in [reference.json](reference.json) are literal:

- **[O] observed** — deterministic model/geometry was regenerated, real Chromium interactions ran, and the included original captures were directly inspected.
- **[P] published** — T200 records Figma's published product-truth rationale for Config 2024. This is not a Figma endorsement, usability result or asset license.
- **[I] inferred** — deriving section primitives and comparison structure from owned part measurements is the proposed transfer.
- **[U] unresolved** — other browsers/assistive technology, OS text scaling, engineering validity, metrology, PDF and physical print remain unobserved.

No Figma supergraphics, logos, custom type, third-party screenshots, remote font/script/style, analytics or service is included. All K3 content and code is original; this package does not invent a separate open-source license or claim production validity.

## Open the original structures

From this package directory, with no build or server:

- Open [the primary numeral-led page](demo/index.html): the seven-row specification leads/alongside the section.
- Open [the geometry-led alternative](demo/geometry-led.html): the section leads and the same table follows; SVG spec placement and part transform also change.
- Select **Low**, **Standard**, and **Extended**. Each uses the same fixed [fixture](demo/fixture.json), not a second fixture or color swap.
- Use **200% + pan**, then focus the drawing and use arrow/Home/End keys. The source viewBox and section markup do not change. The specification has its own focusable horizontal region on narrow screens.

The structural question is whether the technician decides from numeric limits first or inspects the asymmetric shoulder before consulting those limits. Neither layout is declared a universal winner.

### Owned measurement roles

| Dimension | Variant-independent rule | Datum | Owned primitive |
| --- | --- | --- | --- |
| Cap width | 14.00 ±0.10 mm | B | cap-section-width |
| Cap height | low 6.00 / standard 8.00 / extended 10.00 mm, +0.10/−0.00 | A | cap-section-height |
| Stem travel | 2.40 / 3.20 / 4.00 mm, +0.15/−0.05 | A | travel-rule |
| Guided stem width | 4.00 ±0.10 mm | B | stem-guide |
| Adjacent key pitch | 19.05 ±0.05 mm | B | pitch-rule |
| Connector shoulder offset | 2.75 +0.08/−0.02 mm | B | shoulder-guide |
| Offset contact blade | 0.30 ±0.02 mm | A | contact-blade |

All nominal values, unequal tolerances and lower/upper limits are Decimal-derived.

## Deterministic model and verification

```sh
python3 -B demo/core.py --layout spec-led --variant extended --format json
python3 -B demo/core.py --layout geometry-led --variant standard --format normalized-svg
python3 -B demo/core.py --format normalized-svg --scale 1.25
python3 -B verify --output-root /tmp/product-spec-check
```

The installed/copy-safe `verify` resolves only package files and writes only its scratch output. It regenerates every deterministic artifact **twice**, compares expected bytes and normalized semantics, and separately checks:

1. seven dimension/tolerance/datum roles and their owned primitives;
2. exact low/standard/extended heights, travel and 4:1 geometry;
3. lower/upper limit arithmetic, millimetres and two-decimal formatting;
4. same-semantic-content structural alternatives;
5. long-note wrapping and negative paths for clipping, unbroken labels, role/unit/precision/tolerance mutations;
6. physical-only `1.25` resize: **180×120 mm → 225×150 mm**, unchanged `0 0 180 120` viewBox and geometry;
7. exact equality between the generated browser [geometry-data.js](demo/geometry-data.js) and freshly generated report data.

Expected core evidence is in [spec-led JSON](expected/spec-led.json), [geometry-led JSON](expected/geometry-led.json), [primary normalized XML](expected/spec-led.normalized.xml), [alternative normalized XML](expected/geometry-led.normalized.xml), the [physical resize](expected/resized.normalized.xml), and the [six-state report](expected/report.json). SVG namespace entity encoding changes no parsed namespace or geometry and prevents an offline validator from mistaking it for a remote runtime asset.

## Real browser checks and render critique

The optional check uses matching local ChromeDriver and Chromium:

```sh
python3 -B demo/browser_check.py --probe
python3 -B demo/browser_check.py --output-root /tmp/product-spec-browser
```

The recorded host ran **Chromium/ChromeDriver 159.0.8154.112**. The [original browser report](expected/browser-report.json) records **10 passed checks and four captures** over both pages. It exercised all three selections, exact numeric text and section heights, long-note identity, tabular figures, 1440 px and 390 px layouts, 200% pan overflow/end visibility, and unchanged source geometry markup. A local WebDriver control connection is not an application service or remote-content dependency.

Original captures:

- [Numeral-led 1440 px standard](expected/index-1440-standard.png)
- [Geometry-led 1440 px standard](expected/geometry-led-1440-standard.png)
- [Numeral-led 390 px extended at 200%](expected/index-390-extended-200.png)
- [Geometry-led 390 px extended at 200%](expected/geometry-led-390-extended-200.png)

Direct inspection initially found browser-default SVG text scale and two annotation collisions. The model was corrected and new expected hashes/captures were inspected again. The final scoped critique checks the spec/drawing relationship, asymmetric shoulder read, unambiguous tolerance signs, tabular-value scanning, long-note wrap and internal pan affordance. It does **not** establish independent visual QA, screen-reader behavior, other engines, every viewport, OS/browser zoom, or physical-print quality. A successful browser probe is optional evidence and never promoted from unavailable to pass.

## Transfer and exclusions

Transfer the rule **derive form from owned measurement**: name subject dimensions, units, datums and tolerances before designing geometry; use tabular numeric roles; keep physical drawing scale distinct from display zoom; compare information structures over identical content.

Do not copy:

- Figma Config supergraphics, branded type, logos, page code or product vocabulary as decoration;
- geometric primitives without a subject-owned dimension and measurement role;
- rounded, unitless or silently symmetrized limits;
- a fixed K3 value/scale into another product without re-derivation;
- a color-only alternative or a claim that synthetic values are manufacturing/metrology evidence.

The corpus-wide `INDEX.md` is intentionally absent. This package's result is not an independent aggregate completion claim; the shared `--complete` gate must still fail below 12 ready references.
