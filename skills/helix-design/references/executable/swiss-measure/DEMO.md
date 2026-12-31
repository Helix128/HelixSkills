# Swiss measure — executable reference

## Route and evidence boundary

Use `swiss-measure` when a **static** schedule, notice or instruction sheet must derive its column measure and spacing from real copy, information roles and output dimensions. Do not route here for Swiss surface styling, a decorative ratio, interactive responsive behavior or a choice that already requires unperformed physical-legibility proof.

The [machine-readable reference](reference.json) is the metadata source of truth. Evidence labels are not interchangeable:

- **[O] observed** — the original generator's deterministic SVG, normalized XML and normalized JSON were parsed and checked. Observation scope is `export`: raw hashes, coordinates, source roles, wrapping and resizing semantics, not rendered appearance.
- **[P] published** — [Tim Brown's “More Meaningful Typography”](https://alistapart.com/article/more-meaningful-typography/) publishes an account of modular numerical relationships. T200 inspected the live page on 2026-12-31. It does not prescribe this implementation's numbers or establish its quality.
- **[I] inferred** — an 8-unit module, 4-unit baseline, role-led measures and same-copy structural comparison are the proposed HelixSkills transfer, not a historical or source-endorsed template.
- **[U] unresolved** — actual-font raster output, PDF export and physical-print readability were not observed. No generic-font metric, XML bound or successful process is substituted for them.

The brief, fixture, Python model, geometry and workshop copy are original. The event is fictitious. No external code, article text, poster, screenshot, logo, branded trade dress, custom font, remote resource or network call is included. No new open-source license is asserted.

## Open and compare the original alternatives

Open [the schedule-led primary SVG](demo/schedule-led.svg) and [the reading-led alternative SVG](demo/reading-led.svg) directly. Both are static, self-contained XML with no build or server.

| Decision | Schedule-led primary | Reading-led alternative |
| --- | --- | --- |
| Primary measured role | Six session/detail roles at **55 units** | Introduction at **75 units** |
| Other structure | 110-unit introduction and full-row schedule | Separate 71-unit right-hand schedule column |
| Time axis | Three monospaced times end-aligned at `x=54` | The same times end-aligned at `x=115` |
| Content | Same fourteen IDs, roles, visible strings and accessible strings | Same fourteen IDs, roles, visible strings and accessible strings |

The structural alternative changes regions, measures, line wrapping and alignment geometry—not color. The comparison question is: **is the sheet primarily scanned by session time, or read as a sustained invitation before consulting the schedule?** Neither structure is declared a visual or usability winner.

The stress fixture deliberately contains a 97-character title and 29-word introduction. They wrap in both variants while preserving semantic content. Each line is checked against a deterministic, conservative character-width estimate and safe-area bounds. An unbroken token that exceeds the measure is rejected instead of clipped. These estimates are **not** actual font metrics.

The fixed document has 210×280 units of trim, safe area `16..194 × 16..264`, an 8-unit module and a 4-unit baseline. The raw SVG writes the standard namespace with an XML character reference; parsing produces the normal SVG namespace without embedding a remote asset.

## Deterministic core commands

From this package directory:

```sh
python3 demo/core.py --fixture demo/fixture.json --variant schedule-led
python3 demo/core.py --fixture demo/fixture.json --variant reading-led --output /tmp/reading-led.svg
python3 demo/core.py --fixture demo/fixture.json --variant schedule-led --normalized --output /tmp/schedule.xml
python3 demo/core.py --fixture demo/fixture.json --variant schedule-led --scale 1.25 --normalized --output /tmp/resized.xml
python3 demo/core.py --fixture demo/fixture.json --report --output /tmp/geometry.json
```

`--scale 1.25` changes physical dimensions to **262.5×350 mm** and preserves the `0 0 210 280` viewBox, all geometry and all wrapping. It is uniform physical resizing, not responsive reflow or evidence of legibility at the new size.

Run the packaged verification from any working directory, including a copied installed skill:

```sh
python3 -B /path/to/swiss-measure/verify
```

Or direct only scratch output to a chosen directory:

```sh
python3 -B /path/to/swiss-measure/verify --output-root /tmp/swiss-measure-output
```

The runner emits each of six artifacts twice, never overwrites `expected/`, compares actual SHA-256 bytes, canonicalizes raw SVG to normalized XML, and runs semantic and negative assertions. The required `reference.json` argv is `python3 verify --output-root {scratch}`, matching the shared T300 validator interface.

### Expected deterministic artifacts

| Artifact | SHA-256 | Evidence boundary |
| --- | --- | --- |
| [Schedule-led raw SVG](expected/schedule-led.svg) | `6e990af8a12428a054b69d8b8ade7b2764df4ce4a64bba30206c098212a0e987` | Original deterministic geometry. |
| [Reading-led raw SVG](expected/reading-led.svg) | `818ad82bdef9bbb066bdfc31da7d8a3b42830b1462f03ddddbc89becaa6526ca` | Same original fixture, different structure. |
| [Schedule-led normalized XML](expected/schedule-led.normalized.xml) | `79986e60694389a0d37f9a24363d581aa7d4217c8c1e04d0ca031b16d539bb4b` | Module, baseline, 55-unit roles, numeral axis and wrap. |
| [Reading-led normalized XML](expected/reading-led.normalized.xml) | `2730129cb861500eb8dde0a4c09e14a11f7c130d59bbfa8fe0c5f8cb6b4d7af4` | 75-unit introduction, separate schedule and role fidelity. |
| [1.25 resized normalized XML](expected/resized.normalized.xml) | `471619c2591e1e35aea27d43c37dcbb3fc1853575453627fceb4f2036244ce32` | Physical dimensions only; no reflow. |
| [Normalized geometry report](expected/geometry.json) | `ec3f1501487f3cf29bfde83baeac77149d4fc01807270d39f177c8e1b601f777` | Roles, lines, estimated widths, bounds and fixture hashes; not actual glyph metrics. |

The demo SVG bytes also equal the freshly generated raw SVG bytes. The package check makes twelve positive expected-artifact comparisons over its two runs and performs these ten negative assertions per run:

1. color-only/non-structural alternative rejected;
2. one moved time/numeral axis rejected;
3. title-role mutation rejected;
4. text exceeding its declared measure rejected;
5. changed visible copy rejected;
6. changed trim rejected;
7. changed resize viewBox rejected;
8. unbreakable overlong token rejected without output;
9. invalid fixture trim rejected;
10. unknown variant rejected by the CLI.

### Shared validation route

Reuse the integrated T300 validator; this package adds no alternate aggregate pass path:

```sh
python3 -B skills/helix-design/scripts/validate_references.py \
  --root skills/helix-design/references/executable \
  --report /tmp/swiss-measure-reference-report.json
```

The validator copies each package to a disposable working directory and separately executes its required check twice, as well as exercising the package's own internal two-generation loop. An OS-isolated run may be independently recorded by a caller using the T300 interface; this package does **not** claim new network-namespace proof.

## Exact unavailable evidence

`optional_checks` is intentionally empty because no optional capture run was commissioned. This does not assert that raster/PDF tools are absent from the host. Status is explicit in `reference.json`, the transfer trace and packaged verify output:

| Medium | Exact status | What was and was not done |
| --- | --- | --- |
| Raster | `not_run`; render status `unavailable` | No package raster artifact was generated or inspected. XML parsing is not a render observation. |
| PDF | `not_run`; PDF status `unavailable` | No PDF was exported, generated or inspected. |
| Physical proof | `unavailable`; physical proof `not_run` | No printer, paper, physical trim, reading-distance setup or physical inspection was used. |

To upgrade raster evidence, pin the runtime, generate equal-size captures of both variants, inspect longest-copy and numeral behavior directly, and record the actual capture hashes. PDF requires its own export plus inspection of that PDF or a PDF-derived capture. Physical proof requires actual printed output and documented size, device and viewing conditions. None is a required false-pass workaround for the deterministic core.

## What transfers — and what does not

Transfer:

- name trim, safe area, module and baseline before laying out copy;
- choose a measure from content and role, then calculate the longest-copy wrap;
- preserve exact source strings, accessible strings and information roles across structural alternatives;
- align repeated numerals to an explicit axis rather than placing digits by eye;
- distinguish same-content measurement changes from mere palette changes;
- specify when resizing is physical-only and when a separate reflow model is needed;
- inspect actual output separately before claiming visual, PDF or physical quality.

Do not copy:

- source article text, code or assets;
- Niggli material, Müller-Brockmann posters, unauthorized PDFs, logos or branded trade dress;
- Swiss red, Helvetica, golden ratios or asymmetric decoration as a content-free formula;
- these particular 55/75-unit values into unrelated trim and content without recalculation;
- silent clipping, role drift, content drift or a color-only “alternative”;
- a deterministic geometry pass as a raster, PDF, physical, usability, independent-QA or corpus-completion pass.

## Transfer trace and critique route

The [per-reference inspection trace](reference-transfer.trace.json) joins the original brief hash, package fingerprint, published/inferred/export evidence, measured observations, decisions, identical-fixture alternative and explicit unavailable render statuses. Its package fingerprint uses deterministic path, byte-length and file-hash inputs; the trace itself is excluded because it records inspection of that package.

Critique raster output, when separately commissioned, at both the original and 1.25 physical sizes. Check actual-font wrapping, title hierarchy, time alignment, schedule/reading task fit, trim and whether the longer reading-led title becomes unnecessarily fragmented. Record capture-backed defects before changing a measured decision. The present trace records `unavailable`, not an inspected render conclusion.

Corpus-wide `INDEX.md` is deliberately absent and reserved for T340. This second Swiss package does not satisfy the later 12-reference coverage gate by itself.
