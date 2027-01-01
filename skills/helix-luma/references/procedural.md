# Procedural images

Design a rule that is visible in the result. A signed distance field gives precise silhouettes and bands. A flow field gives directional texture. Cellular distance gives territories with controllable size. Seeded sampling gives repeatable variation. Use noise to modulate a property of the design, such as edge displacement or strand thickness, and explain how much variation belongs there.

Use SVG for geometric art that must remain editable or scale cleanly. Use Python for reproducible offline pixels and a reference implementation. Use a fragment shader for independent per-pixel evaluation with live feedback. Switch to a compute pass when the algorithm needs shared data, iterative simulation, or an explicit buffer pipeline.

## Worked example · Interference Plate

![Thin gold contour lines curl around two foci and fade into a deep teal field](../assets/interference.png)

*CPU PNG at 900 × 600 with phase 0.60. The shader uses the same field and palette.*

Brief: create a wide cover texture with tight contours near two off-center foci and quiet edges for overlaid type. A weighted sum of distances to the foci sets the contour levels. The second focus has less weight so it pulls the lines without splitting the composition in two. A sine term warps the levels, a central falloff darkens the perimeter, and a resolution-dependent smoothstep softens the thin bands.

From the skill directory, run the [CPU renderer](../examples/interference.py) with Python 3:

```sh
python3 examples/interference.py plate.png --width 900 --height 600 --phase 0.6
```

Open the self-contained [GLSL / WebGL2 example](../examples/interference.html) in a WebGL2-capable browser. Move **Contour warp** through zero and back to 0.60. Save the PNG at the chosen value. The CPU and shader use the same field, pixel centers and palette. The Python loop flips its image rows to match WebGL's lower-left origin. Compare structure and color with a small tolerance for GPU floating-point and quantization differences.

Check contour placement at both foci, quiet edges, stripe thickness at delivery scale, and exported width and height. On a portrait crop, look for clipped foci before changing the field. For animation, record the time and frame rate, then inspect any seam where the loop restarts. For production shaders, surface compile/link failures and check capture at the requested drawing-buffer size. If WebGL2 is absent, the CPU still preserves the fixed phase and dimensions.

## Versioned local procedural recipes

The original Interference Plate script and shader remain an independent worked example, not a hidden flagship shader backend. For CPU composition use the separate `flagship.procedural.sdf`, `.flow` and `.noise` IDs in a **version-1 image or graphic layer**, rendered with `python -B scripts/luma.py render RECIPE OUTPUT`. Follow a sibling `examples/flagship/procedural/PRO-*/recipe.json` or the [complete editable example](flagship.md#recipe-input-types-and-actual-output-ports). `read` is not an accepted layer type; `type`, `path`, `size` and `operations` belong to the current v1 schema.

A procedural operation consumes the oriented/cropped input dimensions, discards its RGBA and synthesizes replacement RGBA. Keep that input in provenance even when only its dimensions matter. Analytic coordinates use `X=x+0.5,Y=y+0.5`, top-left origin and an unbounded plane; ordinary raster coordinates remain integer pixel centers. No tiling, exact WebGL parity or temporal coherence is promised.

`flow.pixel_samples` **defaults to 1 (N1)**, one sample per output pixel's area center, not implicit four-sample AA. Explicit `pixel_samples:4` is **AA4**: a 4×4 regular subpixel grid, 16 samples averaged for coverage, with the evaluated contour's `.5` softness. Other permitted `2` and `8` choices likewise opt into an N-by-N regular subpixel average (N² samples), with bounded tiled work. It is opt-in AA, not a change to the original compositor defaults and not an alias-free guarantee. `PRO-02` deliberately chooses **4** for line-work legibility and composites a separate panel stage; its additional `reference-grid.json` is review evidence, not an extra procedural source type or outport. Numerous discovery/stage JSON files and editable masks/layers in other flagship cases do not make `read`, `func`, an inline array or an unknown generator accepted renderer inputs.

Current `luma.py` emits one tagged RGBA output plus an optional `--preview`, not SDF-distance, phase/velocity, scalar-noise or shader render-target outports. Preserve the input DAG and masks in the handoff. See [all eight families and their independent-evidence limits](flagship.md) before calling contact sheets visual acceptance or one exact result a universal environment identity.

[WebGL2 reference](https://developer.mozilla.org/en-US/docs/Web/API/WebGL2RenderingContext) · [WebGL best practices](https://developer.mozilla.org/en-US/docs/Web/API/WebGL_API/WebGL_best_practices)
