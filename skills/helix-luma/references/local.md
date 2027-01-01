# Local recipes

Run these commands from the installed `helix-luma` folder. Use Python 3.10 or newer with Pillow 10.1 or newer (including LittleCMS and FreeType) and NumPy. The skill installer copies the package. Install the runtime libraries in a virtual environment if the active Python does not import them.

```sh
python3 -m venv ./luma-env
./luma-env/bin/python -m pip install -r scripts/requirements.txt
./luma-env/bin/python -B examples/local/run_marea.py ./marea-demo
```

On Windows use `luma-env\Scripts\python.exe`. The example takes a new directory and writes its source, masks, recipe files and PNG exports there. Its artwork and grain are generated locally from the included Python source.

## Edit, inspect, and deliver

1. Run `python -B scripts/luma.py inspect INPUT`. Record the oriented dimensions, source mode, orientation tag and presence of an ICC profile. Work in a new output directory and record the intended treatment and the regions to protect.
2. Find a local operation or approximation in the catalog. Build a version 1 JSON recipe with the path to each source, bottom-to-top layers and effect parameters. Keep source assets and explicit font files available at the recipe's relative paths when moving it.
3. Use `python -B scripts/luma.py render recipe.json preview.png --preview 720 --backend cpu`. Inspect the overall image and at 100% before approving a sensitive boundary. Adjust parameters or masks and render to a fresh path. A masked filter may sample outside the mask. Coverage limits where its result is applied.
4. Use `python -B scripts/luma.py render recipe.json final.png`. Open the final PNG and check dimensions, edges, transparent pixels, the protected area and the requested appearance. Deliver the PNG, recipe, dependencies and actual backend events. Retain source and masks, along with any native working file separately requested.

## Recipe fields

- `version: 1`, `size: [width,height]`, `layers` ordered from back to front.
- `type: "image"` or `"graphic"` uses `path` for a Pillow-readable raster. `"text"` uses a live `text` string, `size`, `font_size`, `color`, optional `font` path, `align` and `spacing`. Keep the font file with a portable recipe if type metrics matter. The default font is provided by Pillow and has limited glyph coverage. Specify a font that supports the text and check the rendered glyphs. `"shape"` uses `size`, `color` and `shape: "rectangle"|"ellipse"`.
- An image is oriented before pixel coordinates are used. Optional `crop: [left,top,right,bottom]` uses a half-open rectangle. `operations` use cropped layer coordinates. Then the layer is clipped by its optional mask, uniformly scaled with `transform.scale`, rotated counterclockwise in degrees with `transform.rotate`, and placed by integer `position: [x,y]` relative to the canvas. Rotation can expand the layer.
- `opacity` ranges from 0 to 1. `blend` is `normal`, `multiply`, `screen` or `overlay`. Styles derive from transformed alpha. Start with `{"type":"shadow","offset":[0,8],"blur":6,"color":"#00000060"}`. The CPU effect module lists stroke, glow, overlay, bevel and the other effect controls.
- A mask is a raster path or an object with `path`, geometric `shape`, `select`, or `combine`. Use `bounds: [left,top,right,bottom]` for a rectangle or ellipse, or `points: [[x,y],...]` for a polygon. The mask may use `invert` and `feather` (pixels). A raster mask must match the cropped layer. Its encoded red channel times alpha is coverage. A layer mask clips the layer. An effect's own `mask` limits that adjustment and keeps pixels with zero coverage exact at that step.

## Selection masks

Use `python -B scripts/luma.py mask selection.json mask.png` to render a mask PNG without replacing an existing output. Paths in the selection specification are relative to the JSON file. Save the source, specification and exported mask together. The same mask specification can be used directly wherever a recipe accepts a mask.

For example, this selects the connected region around a point and constrains it to a rectangle. Coordinates refer to the image after EXIF orientation, and the source dimensions must match `size`.

```json
{
  "size": [1200, 800],
  "mask": {
    "combine": "intersect",
    "masks": [
      {"select": "wand", "source": "source.png", "seeds": [[620, 380]], "tolerance": 28},
      {"shape": "rectangle", "bounds": [300, 100, 1000, 700]}
    ],
    "feather": 2
  }
}
```

The wand selects visible pixels connected to each seed by four-way neighbors. It compares each pixel with its seed in oriented sRGB, using the greatest absolute difference among the 8-bit red, green and blue channels. `tolerance` ranges from 0 to 255. Multiple seeds add their connected regions. Fully transparent pixels cannot seed or join a region. Choose seeds and tolerance by inspecting the resulting mask.

For a subject with several colors, the optional GrabCut mode estimates a foreground inside a rectangle. Install `opencv-python-headless` in the same environment before using it. This adds no requirement to ordinary Luma rendering or the wand.

```json
{
  "size": [1200, 800],
  "mask": {
    "select": "grabcut",
    "source": "source.png",
    "bounds": [250, 120, 980, 720],
    "foreground": {"shape": "ellipse", "bounds": [550, 350, 650, 450]},
    "background": {"shape": "rectangle", "bounds": [300, 150, 400, 250]},
    "feather": 1
  }
}
```

`bounds` uses left, top, right and bottom coordinates and must leave background outside the rectangle. Optional foreground and background masks mark known areas and must not overlap. Inspect the result and refine cues or combine with vector regions where needed. GrabCut uses color and edge information, so its boundaries need visual review. [OpenCV GrabCut tutorial](https://docs.opencv.org/4.11.0/d8/d83/tutorial_py_grabcut.html)

Combine at least two masks with `union`, `intersect` or `subtract`. Each input can itself be a raster path, geometric shape, selection or combination. `union` takes the greatest coverage and `intersect` takes the least. `subtract` removes subsequent coverages from the first. Set `invert` and `feather` on an individual mask or on the combined result. Preview at the intended size and inspect protected pixels at full resolution. Feathering intentionally produces partial coverage near edges.

## Color and backend

Pillow applies EXIF orientation and converts embedded profiles to sRGB through LittleCMS while preserving alpha separately. Untagged RGB and gray are interpreted as sRGB. Luma has an 8-bit source boundary. Grayscale 16-bit values map across the full 8-bit range, including a transparent key when present. Other integer and floating-point grayscale sources require an explicit tone map. Use a different workflow if the deliverable requires HDR, floating-point source precision, original ICC space or live vector output. PNG carries an sRGB ICC profile. The compositor uses straight linear float32 RGBA, premultiplied where needed for interpolation, resizing and compositing. Neighbor effects sample transparent pixels beyond the layer edges. Inspect light or dark edges on a contrasting background.

Preview and export use identical full-size operations. A smaller preview is a Lanczos resize of the same result. At 600 px, Marea’s preview has a tolerance of four RGB code values and exact alpha when compared with a resize made from the already quantized PNG. Compare at full size for exact CPU pixel identity with the same environment and inputs. Preview size is an output option and leaves mask coordinates and effect units unchanged.

CPU supports all portable recipes. Install `wgpu==0.33.0` separately in the same environment to try experimental WGSL exposure. `--backend gpu` requests a verified GPU result and records why CPU was used if it falls back. `--backend auto` evaluates the supported operation on the runtime adapter, measures setup, transfer, dispatch, readback and validation, and compares against CPU. The first matching operation returns the CPU result already produced for calibration. For exposure, full reference validation has already produced the entire CPU result, so auto keeps it and avoids repeating the same GPU calibration in the current process. Explicit CPU mode avoids the probe. Request GPU explicitly to exercise actual WGSL output after parity validation. Only exposure has a GPU implementation. CPU covers every executable catalog row. Compare exposure at a maximum absolute error of `2e-6` in linear RGBA, at most one encoded value in PNG RGB and exact alpha. Software adapters, unsupported formats or limits, and failed readback or parity keep the job on CPU.

## Optional editor handoff

For a PSD requested by the user, use the [Photoshop UXP recipe](photoshop.md), and reopen the result to check the actual native features. For XCF, render each required layer on the common canvas with transparency, open the resulting PNGs as layers in GIMP, set their original order and recreate requested native text and masks using the source recipe. Save XCF and reopen to exercise the requested native edits. Keep the local recipe alongside the file so original paths, settings and text remain available. Check any external operation from the catalog in the exact target version using its named menu item or dependency. Photoshop and GIMP are optional for local PNG work.

## Marea

![Two crops of the original cool-gray tide scene and the same composition graded to orange sky and celadon water](../examples/local/previews/comparison.png)

**Selective grade.** The linked sky and water masks protect the sail and moon while two editable gradient maps assign color by linear luminance. Use `marea-edit.json` to change a stop, and compare the layers at full size. The original is available as `marea-source.png`. Pixels where both mask images are zero must have identical RGBA values before and after.

![Marea poster with oversized editable type, orange moon, a tilted strip of water and the full graded scene](../examples/local/previews/poster.png)

**Editable print.** The collage keeps the live title, disk, two image placements, crest graphic, shadows, and footer as separate layers in `marea-poster.json`. Move the orange disk above the tilted strip to inspect the change in overlap or edit `MAREA` to a shorter title. Regenerate the grade before re-rendering the poster if you change its palette. The outputs use Pillow's default font at explicit sizes.

**Device comparison.** Run the demo with `--gpu` in a new folder to render the same masked exposure with CPU and a requested device path. Compare the recorded RGBA delta and actual backend. The CPU remains usable without an adapter. The [Interference Plate](procedural.md#worked-example--interference-plate) provides a separate, interactive WebGL2 procedural example.

## Find an effect

```sh
python -B scripts/luma.py catalog search 'Gaussian Blur'
python -B scripts/luma.py catalog counts
python -B scripts/luma.py catalog recipe 'Photoshop/Filters/Gaussian Blur' source.png > blur.json
python -B scripts/luma.py render blur.json blur.png --backend cpu
```

Use a fresh recipe filename. Search results include an exact ID, memberships in the reference catalogs, backend and status. A local route implements the named general operation with Luma's controls. An approximation includes its visual or control difference. A dependency identifies the target feature and how to check it. Retired entries and submenu headings are searchable. The generated recipe starts with an absolute source path so it can run from any folder. Convert it to a relative path if the source and recipe will move together. The [effect implementation](../scripts/effects.py) lists controls and defaults.

The catalog uses public Photoshop and GIMP documentation as a functional reference. The local effect code and shaders are authored for HelixLuma. Pillow (MIT-CMU as of 13.0), NumPy (BSD-3-Clause with separately licensed bundled components) and optional wgpu-py (BSD-2-Clause) are used through their published packages. The Marea sources use original geometry and seeded fields. See the exact editor documentation URLs inside each catalog result.

## Local flagship recipes

Use the [executable flagship workflow](flagship.md) for local optical, color, depth-of-field, texture, print, relighting, stylization and procedural effects. Eight families provide 17 implemented `flagship.*` IDs and 24 original cases. The same `scripts/luma.py render RECIPE OUTPUT` supports them; there is no flagship route in legacy `catalog search`, `counts` or `recipe`. Copy the sibling `examples/flagship/FAMILY/CASE/` directory to a writable workspace so relative sources and maps stay together.

Flagship scenarios and constraints differ from legacy operations:

- `flagship.bokeh.lens` uses numeric `radius`. `flagship.bokeh.depth` requires an actual untagged raw gray PNG through its `depth` parameter and numeric `focus`/`depth_scale`; `BOK-02` uses `focus:1`, `depth_scale:0.6`, `max_radius:13`. There is no `--bokeh` or `--depth-scale` CLI flag. All bokeh work is in premultiplied linear light and filters RGB **and alpha**; outside RGBA taps retain their geometry weights, allowing intentional transparent-edge loss. A focal plane preserves its source-center RGBA exactly.
- `aperture:"quadratic"` is an explicit primary choice: deterministic finite-cell local convolution, not a Gaussian or a physical measured lens. The omitted/default `aperture:"sampled"` preserves legacy golden-angle sampling with `samples`/`rotation`. Baseline recipes stay sampled.
- Other same-shape RGBA operations preserve alpha except the alpha-synthesizing procedural family. A grain, paper, relight, print or stylize operation preserves source alpha; these same-alpha flagship operations restore hidden RGB where alpha is zero; an operation mask with zero coverage restores the entire original RGBA, including hidden color. This protection does not prevent an earlier filter from sampling outside the mask or changing visible neighboring RGB.
- `scripts/flagship/catalog/*.json` describes real `flagship.*` operation parameters. It is separate from legacy `scripts/catalog.json`: legacy entries have `id`, `memberships`, `state`, `backend`, and optional `recipe`, `gap` or `dependency` information. Its only subcommands are `search`, `counts` and `recipe`; there is no flagship demo route. Do not substitute legacy seeded `noise` for `flagship.texture.grain` or legacy `gaussian_blur` for lens/depth while keeping an editor-parity claim.
- All inputs are read-only. Use actual source orientation/ICC handling, record raw versus oriented/cropped dimensions and keep each dependency and its SHA. The full-size render precedes any `--preview` resizing.

The [original examples and reproducibility handoff](flagship.md) cover all 24 editable branches, explicit output ports, authentic input licensing and separate visual/CPU evidence. `GRA-01`, `GRA-02` and `GRA-03` preserve their original `review.status:"unreviewed"`; generating a new sheet does not change that state or accept a universal portrait/physics result. Existing external catalog rows, status, membership and migration rules stay untouched.
