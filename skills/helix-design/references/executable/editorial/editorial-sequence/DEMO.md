# Editorial sequence — executable reference

## Route and evidence boundary

Use `editorial-sequence` for a genuine multi-piece static programme that needs fixed recognition roles and variable pacing. Do not use it for a one-off notice, Public Theater/Pentagram reconstruction or a PDF/physical-print approval.

The [machine-readable reference](reference.json) is the metadata source of truth.

- **[O] observed** — two-run normalized SVG/XML/JSON geometry over all six pages, plus three listed SVG-derived PNGs generated and directly inspected with rsvg-convert 2.63.5 and River `view_image`.
- **[P] published** — the T200-cited [Pentagram account](https://www.pentagram.com/work/25-years-at-the-public-a-love-story) and [archive entry](https://www.pentagram.com/archive/item/30824) describe historical identity/campaign variation. T302 did not newly observe source posters or import their identity.
- **[I] inferred** — fixed source roles plus real calm/dense sequence changes and original level bars are a transfer hypothesis, not a historical template or campaign-performance result.
- **[U] unresolved** — PDF export/font/color behavior, printer compliance, physical trim/stock/ink and viewing-distance performance remain unavailable.

Source reuse is `reference-only`; demo and evidence are `original`. No new open-source license is asserted. Low Water Assembly, its people/events and all level arrays are fictional originals; no Public Theater artwork, cropped type, logo, code or programme copy is bundled.

## Open the six original pages

[field-order 1](demo/field-order-01.svg) · [field-order 2](demo/field-order-02.svg) · [field-order 3](demo/field-order-03.svg) · [attention-order 1](demo/attention-order-01.svg) · [attention-order 2](demo/attention-order-02.svg) · [attention-order 3](demo/attention-order-03.svg)

All pages use [the same canonical fixture](demo/fixture.json), SHA-256 `bd33532906ce87c3f9f00e124b9708e5702c7366039b17d2ebe2f3945aa66d01`.

| Decision | Field-order primary | Attention-order alternative |
| --- | --- | --- |
| Piece sequence | source → crossing → after | crossing → source → after |
| Pacing sequence | calm → dense → transition | dense → calm → transition |
| Pagination | 01/03, 02/03, 03/03 by actual position | 01/03, 02/03, 03/03 by actual position |
| Source semantics | Same twelve per-piece roles/strings and seven-value level array | Identical inventory, just at new sequence positions |
| Stable recognition | Fixed masthead, title/summary/detail roles, procedural instrument and date/time/venue footer | Same role system |

The comparison question is **whether to establish a quiet observation method first or open with the denser walking score**. Neither order is declared better for attention or attendance. This is an actual sequence alternative, not a palette change.

## Measurable document contract

- Outer SVG: **303×426 mm**, viewBox `0 0 303 426`.
- Trim: **297×420 mm** at `(3,3)`; bleed: **3 mm** on each side.
- Trim-safe bounds: `21..282 × 21..405` (18 mm inset).
- Eight crop marks stay in bleed and never enter the trim.
- Main title measure: 170 mm; summary/detail: 132 mm.
- Date/time/venue measures: **74 / 43 / 105 mm**.
- Baseline declaration: 7 mm; fixed recognition and footer rules remain stable.
- Original procedural graphic: seven `data-level-value` bars per piece, with no borrowed imagery.

The crossing title is **78 characters** and wraps into three lines. The source summary is **51 words** and wraps into six lines. Widths use deterministic conservative character factors, **not actual font metrics**. Long-token overflow fails before an SVG is written.

## Deterministic core and copied installed skill

From the package directory:

```sh
python3 demo/core.py --fixture demo/fixture.json --sequence field-order --page 1 --output /tmp/field-01.svg
python3 demo/core.py --fixture demo/fixture.json --sequence attention-order --page 1 --normalized --output /tmp/attention-01.xml
python3 demo/core.py --fixture demo/fixture.json --report --output /tmp/editorial-sequence-geometry.json
python3 -B /path/to/editorial-sequence/verify --output-root /tmp/editorial-sequence-output
```

The required runner works from any directory and a copied installed skill. It regenerates all six raw SVGs, six normalized XMLs and combined JSON twice; compares expected evidence and committed demo bytes; and checks trim/crop/pagination/copy/role/measure/order/overflow mutation failures without overwriting `expected/`.

| Deterministic artifact | SHA-256 | Boundary |
| --- | --- | --- |
| [field-order page 1](expected/field-order-01.normalized.xml) | `70c2cb33deb7ced3cd1ba9e77510adc39a7124b02884236ad9f0ec2a6834af60` | field-order page 1: canonical geometry, trim, columns and pagination. |
| [field-order page 2](expected/field-order-02.normalized.xml) | `10b40f67a7cba23f6f74fa86a2a39e1b8b59baac0a408a2cb2bc9532468709fa` | field-order page 2: canonical geometry, trim, columns and pagination. |
| [field-order page 3](expected/field-order-03.normalized.xml) | `b3f67ccb27de0e43f08b3e807d51e8d646c109853dd992a6e3807c063fc86bc6` | field-order page 3: canonical geometry, trim, columns and pagination. |
| [attention-order page 1](expected/attention-order-01.normalized.xml) | `7a8b0afdd0b7dea3fd9489df7a137070169675d8c56aa79999101f10847ff37f` | attention-order page 1: canonical geometry, trim, columns and pagination. |
| [attention-order page 2](expected/attention-order-02.normalized.xml) | `66388d4b45d43eba503a670de650a706f439f46e4d9e87765a1038830f8a4001` | attention-order page 2: canonical geometry, trim, columns and pagination. |
| [attention-order page 3](expected/attention-order-03.normalized.xml) | `7f22d94c6a5a7d579ff0074d2d8e62324dd93e5ebbaee8a18523f7a41e86e7d2` | attention-order page 3: canonical geometry, trim, columns and pagination. |
| [Combined geometry](expected/geometry.json) | `aa73504f0d05dbfdc068989fe66eb6379ea660310ccd2126f2c631ef3f22ff6f` | Same semantic inventory, both real sequences, long-copy and normalized bounds. |

The optional `svg-raster-smoke` uses `/usr/bin/rsvg-convert` only when available. Unavailability never counts as a pass and the required core is not a raster check.

## Actual raster inspection

Renderer: **rsvg-convert 2.63.5**, cairo 1.18.6, pango 1.59.0, harfbuzz 15.2.0, fontconfig 2.19.0. The [inspection manifest](expected/raster-inspection.json) records generator, hash, dimensions, direct review and limits.

| Inspected capture | SHA-256 | Direct observation |
| --- | --- | --- |
| [raster-field-order-01-full.png](expected/raster-field-order-01-full.png) | `ad9514347e25f6333e9caec94329270035fbba3067cfa7ecbf0de52b030c3b8b` | 909x1278 field-order page 1 at 3 px per SVG unit: title/summary/detail/speaker roles, seven original level bars, crop marks, three metadata columns and 01/03 remain visible. |
| [raster-field-order-02-full.png](expected/raster-field-order-02-full.png) | `661c1c979d4bd34b6e315f90b6da2fb7b80d6aea52b19713b94b245a8fe109cd` | 909x1278 field-order page 2: long title wraps in three lines, dense bar array and 02/03 pagination do not collide with copy or trim. |
| [raster-sequence-thumbnails.png](expected/raster-sequence-thumbnails.png) | `6ba4d5bb882b100e9f8c0f87fac6ede4ab9342b15650875e806c4f70db466b3b` | 909x426 contact of three 303x426 thumbnails: field source, field crossing and attention crossing; hierarchy/fixed recognition/pagination order are inspectable at thumbnail scale, body copy is not claimed readable at that scale. |

The 303px thumbnails support hierarchy/order inspection only; their body copy is not declared readable. The two 909×1278 pages allow direct long-title/summary/footer review. These observations apply only to the listed rasterizer and output files.

## Transfer and exclusions

Transfer stable programme/venue roles, real page-order alternatives, original subject-derived geometry, explicit long-copy/trim/crop/pagination constraints and separate actual-output review. Do not copy Public Theater/Pentagram identity, typography, artwork, assets or event content; do not hard-code pagination independently of order, mutate per-piece content, silently clip copy, substitute a color swap for sequence, or claim PDF/physical/independent-QA completion from SVG/PNG evidence.

## Unavailable and subsequent checks

- **PDF: not_run.** No PDF was generated or inspected. Export a named PDF standard and inspect fonts, trim, color and PDF-derived renders before upgrading this claim.
- **Physical: unavailable/not_run.** No printer, stock, ink, physical trim or viewing-distance setup was used.
- **OS network isolation: not_run.** Required verification uses local files, but that is not namespace proof.
- **Independent QA: not claimed.** The direct inspection above is the implementation worker’s evidence.

The [transfer trace](reference-transfer.trace.json) joins the published/inferred research, observed geometry/raster, sequence decisions, alternative and inspected critique. Two Editorial references do not complete the 12-reference corpus. `INDEX.md` is intentionally absent and reserved for T340.
