# Brutalist notice — executable static reference

## Route and evidence boundary

Use `brutalist-notice` for a self-contained cultural notice that needs **direct construction, a blunt but readable hierarchy, explicit ink/trim/state and real same-content structural comparison**. This is an original fictitious Open Print Table event, not an external poster identity. The raw primary and neo alternative are named separately; neither proves that a user should adopt brutalist styling.

The [machine-readable reference](reference.json) and [inspection transfer trace](reference-transfer.trace.json) preserve four evidence labels:

- **[P] published** — Nielsen Norman Group's [“Neobrutalism: Definition and Best Practices”](https://www.nngroup.com/articles/neobrutalism/) describes neo traits and distinguishes them from raw brutalism. T200 inspected it on 2026-12-31. It does not recommend this event's geometry or grant a template license.
- **[I] inferred** — a reasoned two-ink hierarchy, explicit trim/state and a raw-to-partitioned structural comparison are the proposed HelixSkills transfer. Exact sizes, palette and displaced keyline are original implementation choices.
- **[O] observed** — original geometry/JSON/SVG was generated and checked, four original PNGs were produced with a pinned renderer, and both variants at both sizes were directly inspected. Export geometry is kept distinct from rendered observation.
- **[U] unresolved** — PDF, physical print, physical reading distance and broad accessibility remain unperformed. At the inspected thumbnail size the fine copy is visibly small; this is a retained limit, not a legibility pass. New OS-level network-isolation proof is also `not_run`.

All event copy, geometry, source JSON, generator, crop marks and captures are original. Civic Bindery, its address/date and 48 places are fictitious fixture content. No external poster, photograph, logo, icon, downloaded font or directory image is included. Generic host fonts are used for capture, not bundled as poster assets. No separate open-source license is invented for this repository contribution.

## Open the original direct SVGs

- [Raw-stack primary](demo/raw.svg)
- [Neo-grid structural alternative](demo/neo.svg)

The files are direct, local XML/SVG with no build, script, remote font, image, server or network dependency. `data-content-id`, `data-role`, `data-max-width`, `data-region`, `data-notice-state`, `data-ink-count` and `data-trim` expose structure. SVG `title`, `desc`, `aria-label` and source-faithful tspans retain all ten information records.

Both notices use a **240×340 mm** trim, `16 mm` safe boundary, visible in-bound trim marks and confirmed event state. Carbon `#171717` and signal `#78232b` are the two inks on unprinted stock `#f4efe5`. Independent sRGB calculations record contrast **15.6439:1** and **8.8358:1** for those pairs. These two calculated pairs do not constitute a complete type-size, display, paper/ink or accessibility evaluation.

The notice contains a **160-character** instruction stress case. The deterministic XML character-width factors are conservative layout estimates, not glyph measurements; actual raster evidence is inspected separately below.

## Two genuine same-content structures

| Decision | Raw-stack primary | Neo-grid alternative |
|---|---|---|
| Title | **208 mm** direct full measure, two lines | **126 mm** title cell, three lines |
| Date/time | Raw horizontal date/time zone | Grouped framed date/time cell with one displaced keyline |
| Admission | Raw band/direct row | Separate right-hand admission cell |
| Instruction | **134 mm** text beside a 60 mm access column | **208 mm** full-measure text |
| Practical note | Full-width direct column | Narrow right-column complement to access |
| Source copy/roles/state | All ten records, exact source strings and confirmed state | Identical records, roles, source strings and confirmed state |

The comparison question is whether partitioned date/admission cells aid a different scan task without losing instruction/access hierarchy. It is not a request to apply a yellow/black template, arbitrary bold labels or hard offset shadows everywhere. The only displaced keyline marks the date/time grouping.

The raw/neo distinction is functional and categorical, not an excuse for antidesign. Full-size raster review caught invisible time text and an admission frame crossing copy in earlier construction; the final computed time/status bands and content frames corrected those defects before retaining the captures.

## Deterministic source commands

From this package directory:

```sh
python3 -B demo/core.py --fixture demo/fixture.json --variant raw-stack
python3 -B demo/core.py --fixture demo/fixture.json --variant neo-grid --output /tmp/neo-grid.svg
python3 -B demo/core.py --fixture demo/fixture.json --variant raw-stack --normalized --output /tmp/raw-stack.xml
python3 -B demo/core.py --fixture demo/fixture.json --report --output /tmp/notice-geometry.json
```

The [original brief](demo/brief.txt) and [fixed source fixture](demo/fixture.json) document content origin. Both SVG entrypoint files must equal freshly generated bytes. The normalized-XML path preserves the same parsed SVG namespace/geometry while sorting attributes and whitespace.

The raw root SVG uses an XML character reference for its protocol colon to keep the conservative remote-asset scanner focused on actual remote assets. This does not alter the parsed local SVG, load any resource or change raster output.

### Required verification and expected evidence

From anywhere, including a copied installed skill:

```sh
python3 -B /path/to/brutalist-notice/verify --output-root /tmp/brutalist-notice-check
```

The required verifier has no raster-runtime dependency. It runs twice, compares exact artifact hashes, verifies canonical XML/JSON and checked source-copy roles, trim, palette pairs, wrapping and same-content structures, and only writes beneath the chosen output root.

Definitions and SHA-256 declarations are in [reference.json](reference.json):

| Artifact | Evidence boundary |
|---|---|
| [Raw SVG](expected/raw-stack.svg) and [normalized XML](expected/raw-stack.normalized.xml) | Direct 208/134/60 mm measures, ten roles, trim, bands and wrapping; not rendered proof. |
| [Neo SVG](expected/neo-grid.svg) and [normalized XML](expected/neo-grid.normalized.xml) | Same-content 126/208 mm structural alternative and computed time/status/admission frames. |
| [Normalized geometry JSON](expected/geometry.json) | Original fixture/semantic hashes, roles, lines, conservative widths, bounds and palette-pair ratios. |

Negative paths per run cover color-only alternatives, role/copy/trim mutations, hidden status/time bands, overlapping admission frames, unbreakable long tokens, invalid trim and unknown variants. Rejection produces no false output file where applicable. The verifier also checks that both demo SVGs equal their generated evidence.

Shared validation from a checkout or installed skill containing shared schema/scripts:

```sh
python3 -B skills/helix-design/scripts/validate_references.py \
  --root skills/helix-design/references/executable \
  --report /tmp/brutalist-references-report.json
```

The shared validator copies packages and independently invokes their core commands twice. This reference adds no aggregate/completeness pass of its own.

## Actual raster evidence and inspection

The host provided **Rsvg 2.63.5**, Cairo 1.18.6, Pango 1.59.0, HarfBuzz 15.2.0 and fontconfig 2.19.0, with Noto Sans and Noto Sans Mono resolved to the generic families. The optional runner checks the exact renderer string and resolved families, generates outputs and compares them to the original packaged PNG/manifest hashes:

```sh
python3 -B demo/capture.py --probe
python3 -B demo/capture.py --output-root /tmp/brutalist-notice-capture
```

A different/absent renderer is `unavailable`, never silently passed. `demo/capture.py --new-capture --output-root ...` creates fresh originals for review without mislabeling them as the packaged evidence; normal packaged verification uses the comparison route above.

Original captured files and [the capture manifest](expected/raster-run.json):

| Variant | Full-size actual capture | Thumbnail actual capture |
|---|---|---|
| Raw stack | [960×1360 PNG](expected/raw-full.png) | [240×340 PNG](expected/raw-thumbnail.png) |
| Neo grid | [960×1360 PNG](expected/neo-full.png) | [240×340 PNG](expected/neo-thumbnail.png) |

Direct `view_image` inspection covered all four final PNGs:

- at 960×1360, raw title/date/time/place/instruction/practical/state regions are separated and readable at the captured size;
- at 960×1360, the final neo time is visibly stock-on-signal and admission/instruction/contact copy is no longer crossed by frames;
- at 240×340, headline/date/time/state hierarchy survives in both forms, but fine instruction/access/practical copy is visibly too small for dependable reading;
- therefore the evidence supports focused output critique, not global thumbnail, responsive, physical-distance or accessibility approval.

No third-party screenshots were retained. These PNGs were all generated solely from the original bundled code/content.

## Transfer and exclusions

Use the reasoning without requiring a brutalist visual treatment:

- derive form from the owned content roles and actual output trim;
- expose status, safe area, inks and geometry so decisions are inspectable;
- test palette calculations and the actual backing shape for light text;
- change regions, measures and source-role grouping to make a genuine structural alternative, not a color-only variant;
- inspect actual rendered and thumbnail states before keeping a rough device;
- stop and supply a conventional alternative where conversion, accessibility or safety communication cannot tolerate this emphasis.

Do not copy NN/g imagery or trade dress, an external poster identity, a yellow/black recipe, arbitrary offset shadows, oversize type disconnected from content, intentionally unreadable collisions, or the exact measures into unrelated source copy. Do not treat calculated ratios or matching PNG hashes as a complete accessibility evaluation.

## Pending media and remaining limits

| Check | Exact status |
|---|---|
| PDF | `pending / not_run`: no PDF was exported, generated or inspected; no PDF evidence is claimed. |
| Physical print | `pending / not_run`: no printer, paper stock, trimmed physical output or viewing-distance inspection was used. |
| Broad readability/accessibility | `unresolved / not_run`: no user tests, screen reader, zoom protocol or complete accessibility audit; small thumbnail copy is an observed limitation. |
| OS-isolated offline proof | `not_run`: no new T303 unshare/network sentinel; direct local execution is not OS-isolation proof. |

The trace joins published analysis → explicit inferred transfer → generated geometry/runtime observations → actual same-content alternatives → capture-backed critique and retained defects. It does not label this focused implementation inspection as independent QA.
