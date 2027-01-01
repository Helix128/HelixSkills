# Executable flagship workflow

Use this guide to turn a brief into an editable, inspectable image with Luma's local CPU operations. No Photoshop, GIMP, network, external generator or artistic-match plug-in is required. Read [recipe fields](local.md#recipe-fields) first, then use this guide for operation selection and evidence handoff.

There are **eight families, 17 implemented `flagship.*` operation IDs and 24 original fixture cases**. Every case below has a real sibling manifest, editable recipe, input, intermediate artifacts and rendered evidence under `examples/flagship/`. This is an installed, executable workflow, not a generic effect suggestion. It is not a claim that every case has independent artistic approval or that all supported environments are pixel-identical.

## Choose the path before copying a recipe

1. **Brief and discovery.** For an edit, use a local raster whose origin, permission and attribution you can substantiate. Do not invent a compatible license or label somebody else's material CC0. Record the brief, intended viewing size, regions that may change, regions that must remain unchanged and desired outports. Run `python -B scripts/luma.py inspect INPUT`. Verify the reported ICC, EXIF orientation, alpha where applicable and **oriented** dimensions before choosing coordinates; the CLI's `size` is oriented, not unoriented. Independently inspect raw image dimensions if the original encoded layout matters. The source is read-only.
2. **Choose a case from the table below.** Inspect its `manifest.json`, `recipe.json`, input and previous/output evidence. Start with the case most like the desired transformation, then substitute your own authorized image and adapt its coordinates. Do not run the family `generate.py` to edit a user photograph; it creates the bundled original test material. `visual_review.py` also does not execute arbitrary or unknown generators.
3. **Make an editable working copy.** Copy the entire case directory, including its relative maps, previous stage and review inputs, to a writable directory with spaces in its path as a portability check. Never edit the installed fixture. Preserve `version: 1` and the flagship operation's `version: 1`; keep `size: [width,height]` in integer canvas-pixel form. Use existing operation parameters from `scripts/flagship/catalog/*.json`, not a newly invented JSON dialect. Stable IDs are discoverable from that separate flagship catalog, not automatically from legacy `catalog search`. The legacy `scripts/catalog.json` keeps its existing external-effect entries and membership/state classification; an external dependency is never converted to a `flagship.*` member by this workflow. Each documented case ID below has an existing local recipe, output and primary branch.
4. **Preview, inspect, edit, reopen and export.** Run the edited recipe on CPU, inspect the actual preview and a native-detail crop, adjust parameters/masks, close the JSON and reopen it. Render again to a **different new destination**. Compare the result against the brief and protected source. Keep the final recipe and its relative input/DAG, not just the PNG.
5. **Handoff with explicit limitations.** Include the [reproducibility handoff](#reproducibility-handoff), source provenance, parameter changes, actual results, exact output dimensions and independent visual status. Report unmeasured performance, unavailable hardware/tests and unreviewed cases rather than implying completion.

The shipped `flagship.*` operations use local Python, Pillow and NumPy and one common version-1 renderer. Use a **new** output for each invocation. Invalid parameters (for example `max_radius: 32.1`), a missing/mismatched map, an unsupported operation or version reports the error and exits **2** without a new output. An existing destination (even a symlink) or collision with a source also refuses the write. `luma.py` does not provide a force/overwrite flag. Output written only after a successful render is no excuse to omit hashes or inspect the actual file. When `--backend gpu` is requested, each flagship operation still runs CPU and publishes its CPU/fallback event; no GPU parity or availability is claimed here.

## A real installed command and editable example

From an installed `helix-luma` skill directory (quote every root if it contains spaces):

```sh
python -B scripts/luma.py inspect "work with spaces/OPT-01/input.png"
```

Here is the complete **OPT-01** recipe. The only edit in this copy is halation `amount`, from `0.6` to `0.45`; the source and the second operation remain unchanged:

```json
{
  "version": 1,
  "size": [65, 65],
  "layers": [{
    "type": "image",
    "path": "input.png",
    "operations": [
      {"op": "flagship.optics.halation", "version": 1,
       "threshold": 0.65, "knee": 0.2, "sigma": 2,
       "amount": 0.45, "tint": "#ff6030", "source_chroma": 0.25},
      {"op": "flagship.optics.bloom", "version": 1,
       "threshold": 0.55, "knee": 0.25, "sigma": 3,
       "amount": 0.25, "source_chroma": 0.75}
    ]
  }]
}
```

For another case copy its actual sibling recipe rather than pasting `OPT-01` fields into an unrelated family. Read parameter defaults and bounds in `scripts/flagship/catalog/`. To rescale an image layer use the existing `transform.scale` after its operations; to resize only the deliverable use `--preview`. To resize and composite first, make an explicit new oriented/cropped input in a local preparation step and record its SHA. Operations happen after crop but before layer transform; coordinates and auxiliary maps refer to the oriented, cropped layer. `--preview 720` is a Lanczos derivative of the full-size result, not an independent low-resolution recipe; it never asks a 65-pixel image to invent more pixels.

```sh
python -B scripts/luma.py render "work with spaces/OPT-01/recipe.json" "results/optics-preview.png" --preview 720 --backend cpu
python -B scripts/luma.py render "work with spaces/OPT-01/recipe.json" "results/optics-final.png"
```

These are the only flagship render arguments: `recipe`, `output`, optional `--preview PIXELS`, optional `--backend auto|cpu|gpu`. There is no `--family` or `--case` option on `luma.py`; those options belong to `visual_review.py`.

## Select from the 24 real fixture branches

Run any case from its sibling directory with `python -B scripts/luma.py render recipe.json /new/path/output.png`. Each case may also declare runnable branches in `manifest.json` as `alternatives`, and a separately editable `evidence.edited_recipe`. Use these as independent branches, not a fictitious universal source -> layered -> masked export supported by all families. Two alternatives may not feed each other's outputs as the previous stage.

| Family / cases | Actual operation IDs and concrete branch content |
| --- | --- |
| **optics** — `OPT-01`, `OPT-02`, `OPT-03` | `flagship.optics.halation`, `.bloom`. Two-scale thresholded glow on impulse/calibration pixels, a masked badge, and an oriented/ICC-transformed photographic scene. In `OPT-01`, `sigma` 2 then 3, `amount` 0.6 then 0.25 and halation tint `#ff6030` are editable choices. Direct optics operations preserve source alpha and hidden RGB; they add no alpha outside a cutout (a separate image layer can composite new coverage). Canonical `expected.size` outputs are `[65,65]`, `[240,150]` and `[120,80]`. The oriented/cropped scene size in `OPT-03` is `[240,160]`, whose source and delivery/canvas dimensions are separately recorded evidence; neither is a canonical `[240,160]` output. |
| **color** — `COL-01`, `COL-02`, `COL-03` | `.grade`, `.selective`. Ordered contrast/saturation, split-tone and black-pixel control; hue/feather/mask green and blue product controls; ICC-plus-EXIF crop, grade and selective treatment. Published OKLab/OKLCh operates sequentially across 1–8 selectors. Example `COL-01`: contrast 1.15, saturation 1.05, split tone `#30405f`/`#f2d2a0`; the separate edited exposure/poster-controlled branch is not the same graph as the primary. Use a zero-valued parameter or omit a mask rather than guessing a new effect node. |
| **bokeh** — `BOK-01`, `BOK-02`, `BOK-03` | `flagship.bokeh.lens`, `.depth`. Deterministic disc with focal controls, authored-depth near/mid/far planes and alpha/mask protection, and ordered background/cutout branch graphs. All primaries use `aperture: "quadratic"`. `BOK-02` uses the same PNG `depth.png` as aux map/input, normalized white code 255 = near, `focus:1`, `depth_scale:0.6`, `max_radius:13`, `depth_tolerance:.025`. Substitute another finite number to refocus; the scalar `depth_scale` is not a `gaussian_blur` parameter. For compatibility, `aperture:"sampled"` retains the golden-angle sampled default for lens and depth, using `samples` and optional `rotation`; omitting `aperture` does **not** silently switch a legacy baseline to quadratic. |
| **texture** — `GRA-01`, `GRA-02`, `GRA-03` | `.grain`, `.paper`. Linear-light seeded PCG64 grain, then authored paper/fibers with zero-centered normalized fBm/hash2 fields. Editable branches include seed 401/402/403, `sigma:.8/.65/.55`, `amount`, `chroma`, highlight protection, fiber length/direction and scale. `GRA-02` applies grain only outside its mask/paper type; `GRA-03` uses subtractive edge-mask geometry. Existing `review.status:"unreviewed"` remains unresolved, including independent sheet generation. These are deterministic synthetic appearances, not measured film/paper profiles or an authorized portrait of a person. |
| **print** — `PRI-01`, `PRI-02`, `PRI-03` | `.duotone`, `.riso`, `.halftone`. Two linear color extremes; two ordered transmittive inks over one positive paper; circle/square SDF half-tone with rotated sampled cells and an independent dot area target. Examples use `PRI-01` gamma `.9`, `PRI-02` orange/teal two inks, +/-2 registration offsets, `.12` grain and `PRI-03` `cell_size:7`, angle `17.5`. Zero-coverage type/control pixels are protected. These are local SDR print models, not measured ink, spectral, CMYK or press profiles; resampled proofs may show preview moiré. |
| **relight** — `REL-01`, `REL-02`, `REL-03` | `.pool`, `.surface`. `pool` is an editable same-pixel 2D oval (e.g. `REL-01 center [80,45], radii [128,112], falloff 1.45, ev .65`); subtract regions with the existing compositor mask. `surface` is relative matte/pool based on authored unscaled normal vectors; `normals:"normals.png"` plus direction, ambient/diffuse and EV is enough to render `REL-02`. A surface map is **not** physical shadowing, specular highlights, occlusion or inferred anatomy. |
| **stylize** — `STY-01`, `STY-02`, `STY-03` | `flagship.stylize.paint`. Same-pixel OKLab bilateral smoothing, L-only smoothing/quantization and original-source Sobel contours with fixed gamut mapping. The cases use radius 2, spatial sigma 1.4/1.25/1.4, range sigma .06/.045/.05, two iterations, 6/10/4 L levels and explicit protection around eye/badge geometry. Use the supplied decorative mask rather than automatic semantic masking. `radius:0` only bypasses bilateral; pre-OKLab exact identity requires `radius:0`, `quantize:0`, `edge_amount:0`. |
| **procedural** — `PRO-01`, `PRO-02`, `PRO-03` | `.sdf`, `.flow`, `.noise`. Original/dedicated area-bounded pattern cases: circle/box SDF primitives (1–16) combined with `smooth_union`, positive-space stream flow with wave bank, and editable normalized-stop `fbm` or `worley` palettes. `PRO-01` uses fill `#f2c14eff`, band spacing 36 and given primitive angles. `PRO-02` opt-in `pixel_samples:4` actually uses an N×N subpixel coverage average and soft `.5` contour to retain fine-stroke legibility; do not replace it with `pixel_samples:3` or implicit shader AA. `PRO-03` use stops with positive, ascending `{0..1}` positions and seeds rather than silently assigning default colors. |

### Recipe input types and actual output ports

Keep `size`, `layers`, `type`, `path`, `crop`, `position`, `mask`, `operations`, `op` and `version` in the current v1 schema. For a procedural handshake use **`type":"image"`**, an existing, Pillow-readable local source path, raster-loaded `size`, **no `func` function and no inline array**; its loaded RGBA is deliberately ignored but its oriented dimensions anchor the pattern:

```json
{"version":1,"size":[512,320],"layers":[{
  "type":"image", "path":"input.png", "operations":[{
    "op":"flagship.procedural.flow", "version":1, "seed":802,
    "pixel_samples":1, "waves":5, "frequency":4, "contours":24,
    "phase":0.3, "line_width":0.08, "softness":0.04,
    "background_color":"#102a33ff", "line_color":"#f2c14eff"
}]}]}
```

The current v1 raster-image path is separate from other local recipes and generator artifacts. Some flagship cases contain discovery/stage JSON, an editable mask and multiple layers; those stages do not create a new source type or output port. `read` is **not** a layer type accepted by `luma.py`: current layers are `image`, `graphic`, `text` or `shape`. A procedural operation may also run in an existing `graphic` layer. See [Procedural generation and defaults](procedural.md).

Actual output behavior is intentionally thin and must be explicit in a handoff:

- Every flagship operation returns one finite, same-shape linear-RGBA array, delivered by the compositor as an sRGB-tagged PNG at the positional `output` path. Without `--preview` that path is the full-size render. With `--preview` the **same positional output path** contains its resized derivative; there is no separate second preview path. If you need both full-size and resized images, render twice to two new destinations.
- `alpha_behavior:"preserve"` is optics, color, texture, print, relight and stylize; `lens` and `depth` **filter** alpha as well as RGB; procedural operations **synthesize** RGBA. A layer mask follows an operation: zero coverage restores original RGBA exactly, while a spatial filter may have sampled beyond that mask.
- There are **no extra image outports** for bloom emission, per-ink plates, false-color depth, normals, motion/distance fields, procedural phase, masks or JSON node graphs. The input depth/normal maps and editable mask files must travel separately. An ICC tag is not a raw depth map, and a contact sheet is not a result graph.
- The `mask` command can export a PNG for a mask JSON per the existing CLI; this is an editable input to the layered recipe, not an extra operation outport. The recipe, explicit source DAG and any preview/output are separate handoff artifacts.
- Alternative and edited branches may include a previous, baseline or neutral no-op. A no-op is only meaningful for its exact source and declared scope; it does not become universal “before/after parity”.

## Color, geometry and sampling essentials

Luma flips/orients an embedded EXIF image, converts embedded ICC to sRGB via LittleCMS, then works in straight, linear-sRGB float32 RGBA. Image pixels at the file boundary are 8-bit except documented grayscale-16-bit conversion; high dynamic range, measured film appearances and Photoshop/GIMP identity are not promised. The compositor is source-over in premultiplied linear RGBA. Spatial gathering excludes hidden RGB and uses transparent outside samples. Alpha-preserving operations restore hidden RGB exactly; a protected pixel remains original RGBA after unrelated layering. The final PNG again contains straight sRGB values plus a deterministic sRGB ICC chunk.

Coordinate semantics differ deliberately:

- **Raster/crop/lens/mask coordinates** are integer pixel centers `(x,y)` with `(0,0)` at the top-left pixel center, before layer transforms. Half-open crop `[left,top,right,bottom]` follows orientation. Crop dimensions and natural original dimensions must not be conflated.
- **Analytic SDF/flow/noise/paper coordinates** use the continuous area with origin at the top-left corner, `X=x+.5,Y=y+.5`, not a second global half-pixel bias. Their value domain is an unbounded plane, not a promised seamless bitmap.
- **Data maps** are untagged gray8 depth and untagged RGB8 normals of exactly matching oriented/cropped dimensions; only EXIF applies, not ICC or sRGB decoding. `depth` nearest/clamps and `surface` normalizes authored vectors. A malformed or mismatched map, or a zero-length normals vector, is rejectable data, not a suggestion to invent geometry. A zero-valued raw-depth code remains valid in its declared relative-depth domain. No physical focal length, lens PSF, disocclusion or automatic depth inferencing is exposed.

Reproducibility tolerances are explicit in the operation's flagship JSON record. `rtol:0`, `atol:0.00002` and usually `png_code_max:1` mean same-runtime exact repeats with configured tolerant comparison across another supported CPU runtime, not arbitrary image equality. Protected alpha and mask-zero RGBA are exact. Random operations declare `determinism:"PCG64"` for grain or `"hash2"` for paper/patterns; deterministic operations declare `determinism:"none"`. SDF has no seed, despite some case manifests recording a shared library seed. Keep the actual runtime, seed and hashes so a comparison is interpreted correctly.

## Independent evidence collection, safely

Inspect original source, previous branch image, mask/map and final output at actual delivery/native scale before giving an artistic judgment. Independent evidence is not just satisfying unit checks or seeing a newly generated contact sheet. Also review crops on a checkerboard, visible alpha, contour legibility and any stage-specific risk. For light and coat effects distinguish “the effect is visible and plausible in this particular scene” from a general fidelity claim about the physical world.

The shipped `scripts/visual_review.py` validates existing fixtures and renders an additional editable/branch/crop evidence bundle without executing a family generator. Inspect it with `--help` before using it. The supported bounded command is:

```sh
python -B scripts/visual_review.py \
  --fixtures "installed package/examples/flagship" \
  --outdir "fresh QA output/visual audit" \
  --family optics --case OPT-03
```

The actual filters are repeatable `--family optics|color|bokeh|texture|print|relight|stylize|procedural` and `--case OPT-01|...|ONE-OF-THE-24-IDS`; default fixtures are the installed flagship root and default scope is all 24. `--outdir` is required, **new or empty**, outside fixture inventory, not itself or reached by a symlink in its parent chain. It never overwrites nonempty or escaped paths. `--no-render` deliberately omits fresh CPU renders and reports them unavailable; it is not proof of current byte/pixel repeatability. The command writes a manifest plus contact sheets, baseline/previous/next comparisons and native history crops, with hashes and parameters. It does not perform an artistic review or make the declared pending grain cases accepted.

Current fixture evidence is prototypical **original-authorship materials** (CC0 dedication in a fixture generator), not a license for substitute user media or a guarantee that its scope matches a new brief. A machine-readable manifest `review` entry stays an actual original verdict, never overwritten by new sheet status. No third-party people picture has been supplied in this fixture set, so “people” is not a validated subject scope. The independent pilot reviewed these **original fixtures, not photographs of people** (Chromium contact-sheet renderer and bounded CPU render audit). Usable conclusions are qualitative and image-specific—subtle optics shapes and mechanical/cartographic line quality—not human anatomy, recognizable identity, skin-tone/performance statistics, pass-rate benchmarking or an assumed training dataset. Audit cases whose main image reaches about 2 MP (`OPT-02`, `PRI-01`, `PRI-02`, `PRO-02`, `STY-01`) are **not a measured performance or headroom target**, least of all for the unmeasured large-sigma optics 2 MP workload. This documentation flow does not promote an individual qualitative result to approval of the original fixture, global family or portrait domain.

Interpret review exit state separately from image validity:

| Command | Exit | Meaning to retain |
| --- | ---: | --- |
| `luma.py render` | 0 | Current recipe rendered and output was written. Potential preview, artistic review or hardware/performance work is separate. |
| `luma.py render` / `visual_review.py` | 2 | Invalid recipe/parameter/map/path, unsafe/nonempty outdir, malformed evidence or incompatible operation. For `render`, no new output; in `visual_review` an early refusal produces no report, while a late structured error may leave a controlled result. Do not bypass or catch it into success. |
| `visual_review.py` | 1 | Scripted checks exist but one failed. Read `failing_checks` and the controlled manifest, not just contact sheets. |
| `visual_review.py` | 0 | All executed structural/numeric checks passed. `valid:true` may still be `status:"valid-with-unavailable-evidence"` and `visual_inspection_complete:false`. `complete_evidence` is literal evidence coverage, **not** complete independent aesthetic acceptance. |

In particular, absent critical-region coordinates are reported as a failed-completeness/unavailable `crop_coordinates` check. When an optional evidence entry uses `null`/`None`, that value is not an invented crop rectangle. `crop_boxes_native:null` permits the explicitly unavailable path; an entry for a declared native crop must be a validated four-integer coordinate array, not `null`. An undocumented/required region never passes through this shortcut. Keep unavailable regions unavailable until reviewer-supplied coordinate evidence exists, not as a permitted zero-size default or hidden skipped pass. If optional critical-region coordinates are truly outside the intended brief, explicitly scope that omission rather than claiming a visual pass. `visual_review` still sets `families[*].review.image_inspection:false` (per-case review) and top-level `visual_inspection_complete:false`; the helper cannot judge artistic quality. There is no HTML report in this workflow; current evidence is Markdown and JSON with PNG images.

Machine precision/performance and visual judgment also remain separate:

- When render evidence is available, `visual_review.py` compares two fresh CPU renders with the referenced output and records separate byte/pixel checks. A recorded golden hash is valid only with its recorded runtime; no cross-version, cross-backend or universal 1:1 claim follows from matching one small fixture.
- **No guaranteed 2 MP performance, headroom or temporal-coherence claim exists.** Existing two-megapixel checks are opt-in probes, not production timings. Optics' two-Gaussian-scale large-`sigma` case at 2 MP has **not** been measured; do not call it performant, real-time, memory bounded for arbitrary input or globally stress-tested.
- Every optional dependency, new clean environment, client, PSD/XCF application and available GPU/evaluation differs from the local CPU fixture. Report missing OpenCV or other optional dependencies, a new environment not installed, unavailable GPU/GUI hardware or an unrun independent pilot separately instead of counting an unavailable probe as a pass.
- The suite still needs independent human/agent pilot decisions and acceptance mapping. No merge/release/no-loss claim is inferred from this documentation, a technical test pass or the contact-sheet generator alone.

## Reproducibility handoff

Hand off a directory rather than a bare rendered filename. A minimal folder contains `source/` (original local/user raster and note), `work/` (relative copy from which the recipe renders), `recipe.json`, `preview.png`, `output.png`, *optional separate* `mask.png`, `manifest.json`, and Markdown handoff notes describing what was actually done. To keep document requirements durable, call out these fields—not arbitrary replacement recipe fields—in either that manifest of record or a handoff table:

| Required handoff item | What is retained / verified |
| --- | --- |
| Brief and exact branch | Original goal, use case, chosen family, case ID, operation `op`+`version:1`, primary/alternative/edited branch, last real edit and seeds. Include previous controls separately rather than mixing branch DAGs. |
| Editable parameters | The actual complete v1 recipe JSON plus changed parameter values, layer order/text/font, crop/mask, controlled regions, `aperture` choice, prior/source maps and recipe SHA-256. No screenshot-only parameter list. |
| Input and SHA foundation | Original input/previous/map/mask/font identity and relative DAG. Read `manifest.json`: present `source_sha256` and/or `input_sha256` fields (not every manifest has `source_sha256`), declared generator `sha256`, and actual `auxiliary_inputs[*].sha256` with all applicable raw/natural, oriented/cropped dimensions. Record original origin/permission/attribution, not a blanket “CC0” for user content. |
| Canonical reference and reproduction outputs | The committed `manifest.json`, its `recipe`, `input`, `previous`, `output`, alternative and edited artifacts, `expected.size`, `expected.sha256`, `expected.numeric`, required `visual_evidence`, `review.status` and provenance. Record SHA and byte size for each actual new result as well; do not overwrite/relabel an original output as yours. |
| Previews, native evidence and coordinates | Original, previous, mask, full-size output, preview and any native proof crop, with coordinates **or explicit unavailable**. Color mode, alpha, oriented/canvas/raw dimensions, profile and path of every delivered image. A visual proof sheet is a newly generated review aid, not an original accepted fixture. |
| Reproduction steps and boundary | Exact command (correct `render` positional output and `--preview`, with `--backend cpu`), substitution/extension steps and “closed JSON, edited parameter, re-rendered another new file” check. Explicit single-RGBA outport semantics, seeds/palette version and contract SHA where the case's manifest provides one. |
| Runtime and deterministic evidence | Actual Python, NumPy and Pillow versions, CPU/platform, events/fallback reason, repeat hashes, same-run bytes and applicable array tolerances. A declared reference tolerance is not auto-acceptance on another environment. |
| Independent visual verdict and residual obligations | Reviewer/context, inspected files/native regions, findings plus mitigations, accepted scope and unmapped crops. Keep `visual_inspection_complete:false` for tool-only runs and `GRA-01|02|03` original unreviewed state; name unmeasured optics 2 MP, the people-photo-out-of-scope qualitative pilot, unavailable dependencies/hardware and all remaining work. |

Before handoff, hash the *actual* recipe and every input/output (for example `sha256sum path` or an equivalent local standard-library tool). Reopen the edited JSON and command from the installed skill, not just the checkout. Then render in another writable directory and compare each output with your declared expectation. The expected original SHA is not a universal guarantee: identify same-runtime exactness vs `atol`/`png_code_max` comparison, dimensions and natural/oriented/crop values explicitly. No file is accidentally overwritten; an intentional identical SHA for `max_radius:0`/neutral effect is documented as such, never used to fabricate a real alternative.

Keep documentation and handoffs in existing Markdown format plus versioned recipe/manifest JSON; do not add a generator, HTML report or new workflow file. Deliver the final artifact together with its complete editable bridge, disclosed limitations and unrun checks—not an assertion that another family, subject or environment has artistic approval.
