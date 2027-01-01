# Craft restraint proof — static executable reference

## Route and evidence boundary

Use this for maintenance/wayfinding instructions where reduction must be decided through information hierarchy and then proved with the longest copy, actual font metrics, trim and raster output. It is not a beige-minimalism preset, a generic sans treatment, a Rams/Vitsœ identity or evidence that a sparse output is universally effective.

The [machine-readable reference](reference.json), [complete reduction rationale](expected/rationale.json), [causal trace](reference-transfer.trace.json) and [raster review](expected/raster-inspection.json) are sources of truth.

- **[O] observed** — two-run canonical geometry and same-content roles; actual host glyph/raster measurements; ten directly opened native-pixel PNGs including delivery/detail/avatar/ornament controls.
- **[P] published** — Vitsœ's [Good design](https://www.vitsoe.com/us/about/good-design) publishes Rams principles including honesty, long-lasting design and “as little design as possible.” The live pointer was inherited from T200 and its page has no identified document version.
- **[I] inferred** — direct instruction-led hierarchy and removal of duplicate emphasis are cross-medium transfer hypotheses, not universal design law or copied product design.
- **[U] unresolved** — PDF/font-embedding/specific print standards, other renderers, physical trim/stock/ink/environmental contrast, VR and physical viewing-distance legibility.

The sign is an original fictional training fixture, **not an approved real-facility isolation procedure**. The longest Spanish translation is authored and bundled in [the same fixture](demo/fixture.json); no web translation or downloaded copy is used. DejaVu 2.37 is measured on the host but not bundled.

## Open the six original deterministic SVGs

- [instruction-led English](demo/instruction-led.svg) — direct action first, one status chip;
- [seal-led English](demo/seal-led.svg) — two-line procedural status seal first, same instructions in the adjacent column;
- [instruction-led longest Spanish](demo/instruction-long.svg);
- [seal-led longest Spanish](demo/seal-long.svg);
- [ornament control A](demo/decor-a.svg) and [ornament control B](demo/decor-b.svg) — bleed-only negative controls, not information iterations.

Both same-language structures contain **exactly the same 15 source roles/strings**: site, title, status, action, condition, three numbered steps, contact, avatar, wayfinding and disclosure. Their `data-reading-order`, positions, measures and emphasis differ. [Rationale JSON](expected/rationale.json) records four named information-bearing iterations, a `why_not_remove` reason for each role and why duplicate status emphasis—not status information—is removed in direct-led.

The seal is original procedural geometry. No Vitsœ/Braun shape, logo, badge artwork, typeface file, real sign or brand asset is bundled.

## Document and verification contract

- Outer SVG: **1728×1236 px**; trim: **1680×1188 px at (24,24)**, representing **420×297 mm**; bleed: **24 px**.
- Safe bounds: `(72,72)` through `(1656,1164)`; eight exact bleed crop marks with minimum `2 px` stroke.
- All meaningful roles stay in safe bounds; no font is below `20 px`; body lines have an 88-character guard.
- Named sRGB contrast pairs measure **5.715:1–11.438:1** against their declared deterministic minima. Numbers/text preserve non-color cues.
- Deterministic character factors/bounds are **not actual glyph metrics**. Actual-PNG and host-font observations remain separately labeled.
- Trims are exact native-pixel crop operations, **no resampling**. Decorative A/B exists only outside the delivered trim.

From an installed package copy, all commands use relative package files and isolated output:

```sh
OUT=$(mktemp -d)
python3 -B demo/core.py --fixture demo/fixture.json \
  --language en --variant instruction-led --output "$OUT/instruction.svg"
python3 -B demo/core.py --fixture demo/fixture.json \
  --language en --variant seal-led --normalized --output "$OUT/seal.xml"
python3 -B demo/core.py --fixture demo/fixture.json --report --output "$OUT/rationale.json"
python3 -B verify --output-root "$OUT/verify"
python3 -B demo/raster.py --probe
python3 -B demo/raster.py --output-root "$OUT/raster"  # only when the probe passes
```

`verify` performs two complete runs, checks committed raw SVG bytes against regeneration, normalized XML/JSON hashes, semantic role order, same-content variants, trim/crop/bounds and reduction rationale. It also checks 14 negative paths per run for altered crop/copy/role/canonical bounds/baselines, stale semantic hashes, nonstructural alternatives, missing roles, contrast failure, foreign decoration/objects, long tokens and malformed input. It never writes package inputs.

The optional raster probe reports unavailable dependencies with a reason instead of passing. In the packaged observation, rsvg **2.63.5**, Pillow **13.0.0**, fontTools **4.69.1**, ImageMagick **7.1.2-39** and installed DejaVu **2.37** were available and actually run.

## Actual font and native-pixel inspection

The [actual font/raster report](expected/raster-report.json) measures every line's advance and ink bbox against its measure and safe area, checks line collisions and verifies seal containment. The avatar `AV` at DejaVu Sans Bold `28 px` has `41.438 px` advance and a measured `42×20 px` ink region inside its **72×72 px** unit with a **7 px** guard.

The ten final images below were opened with River `view_image` at native size (`scale=1.0`). Earlier seal overflow, actual-measure overflow and a badly bounded detail crop were rejected and regenerated; they are not evidence in this package.

| Final native-pixel capture | Direct observation |
| --- | --- |
| [instruction full](expected/raster-instruction-full.png), `1728×1236` | Dominant direct action, status chip, gate, three steps and complete footer. |
| [seal full](expected/raster-seal-full.png), `1728×1236` | Two centered status lines wholly inside the ring; same semantic instruction structure remains available. |
| [long instruction full](expected/raster-instruction-long-full.png), `1728×1236` | 733 source characters, three action lines, complete translated condition/steps/wayfinding. |
| [long seal full](expected/raster-seal-long-full.png), `1728×1236` | Two-line EQUIPO DETENIDO inside the seal and complete long-copy alternatives. |
| [decor A](expected/raster-decor-a.png) / [decor B](expected/raster-decor-b.png), each `1728×1236` | Visible bleed-only dot changes; identical stripped canonical semantic XML. |
| [instruction delivery](expected/raster-instruction-delivery.png), `1680×1188` | Exact native-pixel trim; no clipped text or avatar at delivery. |
| [long instruction delivery](expected/raster-instruction-long-delivery.png), `1680×1188` | Exact long-copy trim with every translated role complete. |
| [long body detail](expected/raster-instruction-long-detail.png), `1450×735` | Complete action, 0-bar condition and all three steps, with no clipped neighboring roles. |
| [avatar unit](expected/raster-avatar-unit.png), `240×180` | Full 72×72 unit, separator and centered initials at native pixels. |

Ornament A/B differs in **7117 actual RGB pixels** while semantic XML is unchanged. Instruction-versus-seal differs in **223454 pixels** (about **31.4×** the ornament delta), but that measurement is descriptive, not a quality score. Ornament is excluded from both deliveries and never counted as an information iteration.

## Transfer and limits

Transfer the explicit decision process: choose the role that should lead, compare genuine same-content structures, record what reduction retains/removes, test the longest provided translation and inspect real font/raster/trim output. Do not copy source identities or treat this fictional sign as a safety procedure or user-performance result.

No PDF, VR scene, physical print or physical-distance claim is made. No aggregate corpus-completeness claim is made; `INDEX.md` remains reserved for T340.
